import argparse
import json
import sys
import time
from . import __version__
from .config import load_config, save_config, validate_config
from .controller import Controller
from .proxy import CaptureProxy
from .install import NAME, install, uninstall
from .registry import backend_choices, catalogue
from .adapters import probe_connection
from .capabilities import build_report

def main():
    parser = argparse.ArgumentParser(description=NAME + ": engine-native Read / Write tok/s.")
    parser.add_argument("--version", action="version", version=NAME + " " + __version__)
    parser.add_argument("--backend", choices=backend_choices())
    parser.add_argument("--upstream", help="Engine base URL (not the capture proxy)")
    parser.add_argument("--model", help="Exact model name; empty means automatic")
    parser.add_argument("--proxy-port", type=int)
    parser.add_argument("--headless", action="store_true", help="Run the proxy and print numeric samples")
    parser.add_argument("--samples", type=int, default=0, help="Print this many samples, then exit")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--install", action="store_true", help="Install for the current user")
    mode.add_argument("--uninstall", action="store_true")
    mode.add_argument("--prepare-uninstall", action="store_true", help=argparse.SUPPRESS)
    mode.add_argument("--prepare-update", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--yes", action="store_true", help="Confirm command-line uninstall")
    mode.add_argument("--list-engines", action="store_true", help="List bundled engine integrations without opening a connection")
    mode.add_argument("--check-connection", action="store_true", help="Read timing capabilities without saving settings or submitting inference work")
    args = parser.parse_args()
    if args.prepare_uninstall or args.prepare_update:
        from .lifecycle import prepare_installer_removal
        try:
            prepare_installer_removal(updating=args.prepare_update)
        except (OSError, ValueError, RuntimeError) as exc:
            parser.exit(20, str(exc) + "\n")
        return
    if args.list_engines:
        print(json.dumps(catalogue(), indent=2))
        return
    if args.install:
        print(install())
        return
    if args.uninstall:
        if not args.yes:
            if not sys.stdin or not sys.stdin.isatty():
                parser.error("Use --uninstall --yes to confirm removal.")
            if input("Uninstall " + NAME + "? [y/N] ").lower() != "y":
                return
        print(uninstall())
        return
    config = load_config()
    changes = {key: getattr(args, key) for key in ["backend", "upstream", "model", "proxy_port"] if getattr(args, key) is not None}
    config = validate_config({**config, **changes})
    if args.check_connection:
        try:
            resolved, value = probe_connection(config)
            print(json.dumps(build_report(resolved, value), indent=2))
        except (OSError, ValueError, RuntimeError) as exc:
            print(json.dumps({"connection": "unavailable", "message": str(exc)}, indent=2))
            parser.exit(1)
        return
    if changes:
        save_config(config)
    if config["upstream"] in (f"http://127.0.0.1:{config['proxy_port']}", f"http://localhost:{config['proxy_port']}"):
        parser.error("Upstream URL cannot be the capture proxy itself.")
    controller = Controller(config)
    from .package_identity import is_store_install
    proxy = None
    if not is_store_install():
        try:
            proxy = CaptureProxy(controller.get_connection_config, controller.store, config["proxy_port"], controller.route_request)
        except OSError:
            if config['backend'] != 'auto':
                raise
            proxy = CaptureProxy(controller.get_connection_config, controller.store, 0, controller.route_request)
        if proxy.port != config['proxy_port']:
            controller.configure({**config, 'proxy_port': proxy.port})
        proxy.start()
    controller.start()
    try:
        if args.headless or args.samples:
            index = 0
            while (not args.samples or index < args.samples) and not controller.setup.removing:
                print(json.dumps(controller.snapshot(), allow_nan=False), flush=True)
                index += 1
                time.sleep(1)
        else:
            from .gui import run
            run(controller, proxy)
    except KeyboardInterrupt:
        pass
    finally:
        controller.close()
        if proxy: proxy.close()
