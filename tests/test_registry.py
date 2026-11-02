import contextlib
import io
import json
import unittest
from unittest.mock import patch
from token_speedometer import cli
from token_speedometer.adapters import MetricsAdapter, probe_connection, response_timing, models
from token_speedometer.capabilities import build_report, format_report
from token_speedometer.config import validate_config
from token_speedometer.controller import Controller
from token_speedometer.registry import backend_choices, catalogue, engines, get_engine
from token_speedometer.state import empty


def metrics(model="m", full=True, total=2000, seconds=1):
    fields = {"generation_tokens_total": 101, "prompt_tokens_total": total,
              "num_requests_running": 0, "num_requests_waiting": 0}
    if full:
        fields.update(request_prefill_kv_computed_tokens_sum=total,
                      request_prefill_time_seconds_sum=seconds,
                      request_prefill_kv_computed_tokens_count=1,
                      request_prefill_time_seconds_count=1,
                      request_generation_tokens_sum=101,
                      request_generation_tokens_count=1,
                      request_decode_time_seconds_sum=2,
                      request_decode_time_seconds_count=1)
    return "\n".join(f'vllm:{name}{{model_name="{model}"}} {value}' for name,value in fields.items())


class RegistryTests(unittest.TestCase):
    def test_every_registered_backend_is_accepted_by_settings(self):
        self.assertTrue({"auto", "vllm", "llamacpp", "ollama", "native"}.issubset(backend_choices()))
        self.assertEqual(len({entry["id"] for entry in catalogue()}),len(engines()))
        for spec in engines():
            self.assertEqual(validate_config({"backend":spec.key})["backend"],spec.key)
        with self.assertRaises(ValueError):
            validate_config({"backend":"not-installed"})

    def test_capture_adapter_cannot_be_misinterpreted_as_llama_metrics(self):
        with self.assertRaises(ValueError):
            MetricsAdapter().sample("llamacpp:prompt_tokens_total 20", {"backend":"native"}, 0)
        with self.assertRaises(ValueError):
            get_engine("not-installed")

    def test_switching_selected_model_starts_a_new_counter_baseline(self):
        adapter=MetricsAdapter()
        adapter.sample(metrics("one",total=1000,seconds=1), {"backend":"vllm","model":"one"},0)
        value=adapter.sample(metrics("two",total=4000,seconds=2), {"backend":"vllm","model":"two"},1)
        self.assertEqual(value["read"]["rate"],2000)
        self.assertEqual(value["read"]["kind"],"Run average")
        self.assertFalse(value["read"]["new"])

    def test_registry_drives_model_list_route_and_payload_fields(self):
        with patch("token_speedometer.adapters.fetch",return_value='{"models":[{"name":"coder:small"}]}') as fetch:
            value=models({"backend":"ollama","upstream":"http://localhost:11434"})
        self.assertEqual(value,["coder:small"])
        self.assertTrue(fetch.call_args.args[0].endswith("/api/tags"))
        with patch("token_speedometer.adapters.fetch",return_value='{"data":[{"id":"atom-coder"}]}'):
            self.assertEqual(models({"backend":"vllm","upstream":"http://localhost:8000"}),["atom-coder"])

    def test_auto_model_listing_uses_the_detected_engine_route(self):
        with patch("token_speedometer.adapters.detect",return_value={"backend":"ollama","upstream":"http://localhost:11434"}), \
             patch("token_speedometer.adapters.fetch",return_value='{"models":[{"name":"m"}]}') as fetch:
            self.assertEqual(models({"backend":"auto","upstream":"http://localhost:8000"}),["m"])
        self.assertEqual(fetch.call_args.args[0],"http://localhost:11434/api/tags")


class CapabilityTests(unittest.TestCase):
    def test_metrics_connection_does_not_imply_native_phase_timing(self):
        config={"backend":"vllm","model":"m"}
        value=MetricsAdapter().sample(metrics(full=False),config,0)
        report=build_report(config,value)
        self.assertEqual(report["connection"],"connected")
        self.assertEqual((report["read"],report["write"],report["live_write"]),
                         ("not_reported","not_reported","not_reported"))
        self.assertIsNone(value["read"]["rate"])

    def test_completed_timing_is_distinct_from_continuous_live_timing(self):
        config={"backend":"vllm","model":"m"}
        report=build_report(config,MetricsAdapter().sample(metrics(),config,0))
        self.assertEqual((report["read"],report["write"],report["live_write"]),
                         ("reported","reported","not_reported"))

    def test_live_decode_counter_group_is_identified_without_prefill(self):
        text=metrics(full=False)+'\n'+'\n'.join([
            'vllm:time_to_first_token_seconds_count{model_name="m"} 1',
            'vllm:inter_token_latency_seconds_sum{model_name="m"} 2',
            'vllm:inter_token_latency_seconds_count{model_name="m"} 100'])
        config={"backend":"vllm","model":"m"}
        report=build_report(config,MetricsAdapter().sample(text,config,0))
        self.assertEqual(report["read"],"not_reported")
        self.assertEqual(report["write"],"reported")
        self.assertEqual(report["live_write"],"reported")

    def test_capture_health_check_does_not_claim_a_timing_measurement(self):
        config=validate_config({"backend":"ollama"})
        with patch("token_speedometer.adapters.fetch",return_value='{"version":"fixture"}') as fetch:
            resolved,value=probe_connection(config)
        report=build_report(resolved,value)
        self.assertEqual(fetch.call_count,1)
        self.assertTrue(fetch.call_args.args[0].endswith("/api/version"))
        self.assertEqual(report["connection"],"connected")
        self.assertEqual(report["read"],"unverified")
        self.assertEqual(report["write"],"unverified")

    def test_partial_native_response_reports_only_provided_phase(self):
        value=response_timing({"done":True,"eval_count":100,"eval_duration":2000000000},"ollama","m",1)
        report=build_report({"backend":"ollama"},value)
        self.assertEqual((report["read"],report["write"],report["live_write"]),
                         ("not_reported","reported","not_reported"))
        self.assertEqual(value["write"]["rate"],50)

    def test_offline_state_cannot_reuse_a_stale_verified_capability(self):
        value=response_timing({"timings":{"prompt_per_second":1200,"predicted_per_second":50}},"native","m",1)
        value["online"]=False
        report=build_report({"backend":"native"},value)
        self.assertEqual(report["read"],"unverified")
        self.assertEqual(report["write"],"unverified")

    def test_unknown_timing_does_not_mark_a_custom_engine_supported(self):
        report=build_report({"backend":"native"},empty())
        self.assertEqual(report["connection"],"unverified")
        self.assertEqual(report["read"],"unverified")
        self.assertIn("Not yet verified",format_report(report))

    def test_report_excludes_settings_secrets_and_unrelated_payloads(self):
        config={"backend":"native","auth_env":"PRIVATE_KEY_VARIABLE","key":"PRIVATE_KEY"}
        value=empty();value.update(prompt="PRIVATE_PROMPT",response="PRIVATE_REPLY")
        text=json.dumps(build_report(config,value))
        for private in ["PRIVATE_KEY_VARIABLE","PRIVATE_KEY","PRIVATE_PROMPT","PRIVATE_REPLY"]:
            self.assertNotIn(private,text)

    def test_presentation_change_preserves_the_report_and_timing(self):
        controller=Controller(validate_config({"backend":"vllm","model":"m"}))
        controller.value=MetricsAdapter().sample(metrics(),controller.config,0)
        before=controller.capability_report()
        controller.update_view_settings(appearance="dark")
        self.assertEqual(controller.capability_report(),before)
        self.assertEqual(controller.snapshot()["write"]["rate"],50)


class DiagnosticCommandTests(unittest.TestCase):
    def invoke(self,args):
        stream=io.StringIO()
        with patch("sys.argv",["etincelles-token-meter",*args]),contextlib.redirect_stdout(stream):
            cli.main()
        return json.loads(stream.getvalue())

    def test_catalogue_does_not_load_settings_or_open_a_proxy(self):
        with patch.object(cli,"load_config",side_effect=AssertionError("Settings should not be read")), \
             patch.object(cli,"CaptureProxy",side_effect=AssertionError("Proxy should not start")):
            result=self.invoke(["--list-engines"])
        self.assertTrue({"vllm","llamacpp","ollama","native"}.issubset({item["id"] for item in result}))

    def test_probe_overrides_do_not_save_preferences_or_start_a_proxy(self):
        with patch.object(cli,"load_config",return_value=validate_config({})), \
             patch.object(cli,"save_config",side_effect=AssertionError("Probe must not save")), \
             patch.object(cli,"CaptureProxy",side_effect=AssertionError("Proxy must not start")), \
             patch("token_speedometer.adapters.fetch",return_value=metrics()) as fetch:
            result=self.invoke(["--check-connection","--backend","vllm","--upstream","http://127.0.0.1:18000","--model","m"])
        self.assertEqual(result["read"],"reported")
        self.assertEqual(fetch.call_args.args[0],"http://127.0.0.1:18000/metrics")

    def test_connection_failure_is_reported_with_nonzero_exit(self):
        stream=io.StringIO()
        with patch("sys.argv",["meter","--check-connection","--backend","vllm"]), \
             patch.object(cli,"load_config",return_value=validate_config({})), \
             patch.object(cli,"probe_connection",side_effect=OSError("Engine unavailable")), \
             contextlib.redirect_stdout(stream):
            with self.assertRaises(SystemExit) as exc:
                cli.main()
        self.assertEqual(exc.exception.code,1)
        self.assertEqual(json.loads(stream.getvalue())["connection"],"unavailable")

    def test_read_only_diagnostics_reject_install_and_uninstall_modes(self):
        for action in ("--install","--uninstall"):
            with self.subTest(action=action), patch("sys.argv",["meter","--check-connection",action]), \
                 patch.object(cli,"install",side_effect=AssertionError("Must not install")), \
                 patch.object(cli,"uninstall",side_effect=AssertionError("Must not uninstall")), \
                 contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as exc:
                    cli.main()
            self.assertEqual(exc.exception.code,2)
