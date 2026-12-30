"""Tk desktop speedometers; all network work stays off the UI thread."""
import math
import time
from . import __version__
from .idle_display import IdleDisplay
from .session import MODES, graph_points
from .config import save_config
from .bubble import BubbleWindow
from .appearance import desktop_reader, resolved_mode
from .registry import backend_choices
from .capabilities import format_report
from .theme import palette
from .theme import WHITE, PANEL, MUTED, INK, GREEN, GOLD, TRACK, BORDER, READ_INK, WRITE_INK, asset, rounded_points
from .install import NAME, install, uninstall, set_startup, shortcut_paths

BG, TEXT = WHITE, INK
READ, WRITE = GREEN, GOLD

def number(value):
    if value is not None and 0 < value < 10:
        if value < .01:
            return "<0.01"
        return f"{value:.2f}" if value < 1 else f"{value:.2f}".removesuffix("0")
    return "--" if value is None else f"{value:,.1f}"

def limit(value, current):
    if value is None or value <= current:
        return current
    power = 10 ** math.floor(math.log10(value))
    return next((x * power for x in (1, 2, 5, 10) if x * power >= value), 10 * power)

def write_limit(rate, recent):
    """Keep a slow model readable even after a faster model ran."""
    highest = max(rate or 0, max(recent, default=0))
    return limit(highest, 5) if highest else 100

def dial_extent(fraction):
    # In Windows Tk a subpixel arc can round both ends to the same point
    # and paint an entire circle. The needle still shows the actual fraction.
    return fraction * 180 if fraction * 180 >= 1 else 0

def age(item):
    stamp = item.get("updated_at")
    if stamp is None:
        return item.get("kind", "Unavailable")
    elapsed = max(0, time.monotonic() - stamp)
    return item["kind"] + (f" / {elapsed:.0f}s ago" if elapsed >= 2 else " / just measured")

def history_labels(record, index=-1):
    rates, count = record["rates"], record["count"]
    if not rates:
        return "Awaiting readings", ""
    if index >= 0:
        return f"Reading {count - len(rates) + index + 1}", number(rates[index]) + " tok/s"
    left = f"Last {len(rates)} of {count}" if count > len(rates) else f"{count} reading" + ("s" if count != 1 else "")
    return left, "Latest " + number(rates[-1])

def run(controller, proxy):
    try:
        import tkinter as tk
        from tkinter import ttk, messagebox
    except ImportError:
        from .gtk_gui import run as gtk_run
        return gtk_run(controller, proxy)
    from tkinter import font as tkfont
    reader = desktop_reader()
    theme_mode = resolved_mode(controller.get_config().get("appearance", "system"), reader)
    colors = palette(theme_mode)
    BG, TEXT, INK, PANEL, MUTED, TRACK, BORDER, READ_INK, WRITE_INK, GREEN, GOLD = (
        colors["bg"], colors["text"], colors["text"], colors["panel"], colors["muted"],
        colors["track"], colors["border"], colors["read_text"], colors["write_text"],
        colors["read"], colors["write"])
    READ, WRITE = GREEN, GOLD
    pills = []
    root = tk.Tk()
    root.title(NAME)
    root.configure(bg=BG)
    root.resizable(False, False)
    root.attributes("-topmost", bool(controller.get_config()["always_on_top"]))
    shell = BubbleWindow(root)
    root.brand_icon = tk.PhotoImage(file=str(asset("etincelles-128.png")))
    root.iconphoto(True, root.brand_icon)
    root.brand_logo = tk.PhotoImage(file=str(asset("etincelles-64.png"))).subsample(2, 2)
    def close_view():
        config = controller.get_config()
        if root.state() == "normal":
            config.update(x=root.winfo_x(), y=root.winfo_y())
            save_config(config)
        root.destroy()
    root.protocol("WM_DELETE_WINDOW", close_view)
    root.bind("<Alt-F4>", lambda _event: close_view())
    frame = tk.Frame(root, bg=BG, padx=24, pady=20)
    frame.pack()
    header = tk.Frame(frame, bg=BG)
    header.pack(fill="x")
    logo = tk.Label(header, image=root.brand_logo, bg=BG)
    logo.pack(side="left", padx=(0, 10))
    title_box = tk.Frame(header, bg=BG)
    title_box.pack(side="left")
    title = tk.Label(title_box, text=NAME, bg=BG, fg=TEXT, font=("Segoe UI", 13, "bold"))
    title.pack(anchor="w")
    subtitle = tk.Label(title_box, text=f"{__version__}  /  NATIVE PREVIEW" if controller.setup.native_only else "READ / WRITE SPEEDS", bg=BG, fg=MUTED, font=("Segoe UI", 8))
    subtitle.pack(anchor="w")
    for item in (header, logo, title_box, title, subtitle):
        shell.bind_drag(item)
    def header_button(text, action):
        result = tk.Button(header, text=text, command=action, bg=BG, fg=MUTED,
                           activebackground=PANEL, activeforeground=INK, relief="flat",
                           borderwidth=0, padx=7, pady=2, font=("Segoe UI", 15),
                           cursor="hand2", takefocus=True)
        result.pack(side="right", padx=(3, 0))
        return result
    header_button("\u00d7", close_view)
    header_button("\u2212", shell.minimize)
    menu_button = tk.Menubutton(header, text="\u22ef", bg=BG, fg=MUTED, relief="flat",
                               activebackground=PANEL, activeforeground=INK, padx=7, pady=2,
                               font=("Segoe UI", 16), cursor="hand2", takefocus=True)
    menu_button.pack(side="right", padx=(3, 0))
    menu = tk.Menu(menu_button, tearoff=False, bg=BG, fg=INK, activebackground=PANEL,
                   activeforeground=INK, borderwidth=0, selectcolor=TEXT)
    menu_button["menu"] = menu
    def pill_button(parent, text, command):
        font = tkfont.Font(family="Segoe UI", size=-min(21, round(root.winfo_fpixels("1i") * 10 / 72)))
        width = font.measure(text) + 28
        button = tk.Canvas(parent, width=width, height=34, bg=BG, highlightthickness=0,
                           cursor="hand2", takefocus=True)
        shape = button.create_polygon(rounded_points(1, 1, width-2, 32, 16), smooth=True,
                                       splinesteps=24, fill=PANEL, outline=PANEL)
        text_item = button.create_text(width/2, 17, text=text, fill=INK, font=font)
        pills.append((button, shape, text_item))
        def invoke(_event=None):
            button.focus_set()
            command()
        button.bind("<Button-1>", invoke)
        button.bind("<Return>", invoke)
        button.bind("<space>", invoke)
        button.bind("<Enter>", lambda _event: button.itemconfigure(shape, fill=BORDER))
        button.bind("<Leave>", lambda _event: button.itemconfigure(shape, fill=PANEL))
        button.bind("<FocusIn>", lambda _event: button.itemconfigure(shape, outline=GREEN))
        button.bind("<FocusOut>", lambda _event: button.itemconfigure(shape, outline=PANEL))
        return button
    engine = tk.StringVar(value="Connecting to engine...")
    model = tk.StringVar()
    tk.Label(frame, textvariable=engine, bg=BG, fg=MUTED, anchor="w", font=("Segoe UI", 9)).pack(fill="x", pady=(15, 0))
    # Tk scales point fonts with DPI, but canvas coordinates use physical pixels.
    # Leave room for the header, wrapped status, controls and taskbar on small screens.
    dpi_scale = root.winfo_fpixels("1i") / 96
    scale = max(1.0, min(dpi_scale, (root.winfo_screenwidth() - 56) / 490,
                         (root.winfo_screenheight() - 112 - 230 * dpi_scale) / 341))
    tk.Label(frame, textvariable=model, bg=BG, fg=TEXT, anchor="w", wraplength=round(475 * scale),
             font=("Segoe UI", 10)).pack(fill="x")
    def dial_font(family, points, *style):
        return (family, -round(points * 96 / 72 * scale), *style)
    canvas = tk.Canvas(frame, width=round(490 * scale), height=round(341 * scale),
                       bg=BG, highlightthickness=0)
    canvas.pack(pady=(8, 0))
    status = tk.StringVar()
    # Keep the controls still when the first timing changes a short status to two lines.
    # The row can still grow to show a longer diagnostic in full.
    status_area = tk.Frame(frame, bg=BG)
    status_area.pack(fill="x", pady=(2, 10))
    status_font = tkfont.Font(family="Segoe UI", size=9)
    status_area.rowconfigure(0, minsize=2 * status_font.metrics("linespace") + 4)
    status_area.columnconfigure(0, weight=1)
    tk.Label(status_area, textvariable=status, bg=BG, fg=MUTED, anchor="nw", wraplength=round(490 * scale),
             justify="left", font=status_font).grid(row=0, column=0, sticky="nsew")
    controls = tk.Frame(frame, bg=BG)
    controls.pack(fill="x")
    def copied():
        root.clipboard_clear()
        root.clipboard_append(f"http://127.0.0.1:{proxy.port}")
        status.set("Capture URL copied. Use it in place of your engine's base URL.")
    if proxy:
        pill_button(controls, "Copy capture URL", copied).pack(side="right")
    else:
        pill_button(controls, "Connection details", lambda: messagebox.showinfo("Native monitoring", controller.setup.report(), parent=root)).pack(side="right")
    combo_style = ttk.Style(root)
    combo_style.theme_use("clam")
    def style_inputs():
        combo_style.configure("Meter.TCombobox", background=PANEL, fieldbackground=PANEL,
            foreground=TEXT, arrowcolor=MUTED, bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER)
        combo_style.map("Meter.TCombobox", fieldbackground=[("readonly", PANEL)],
                        foreground=[("readonly", TEXT)], selectbackground=[("readonly", BORDER)],
                        selectforeground=[("readonly", TEXT)])
        root.option_add("*TCombobox*Listbox.background", PANEL)
        root.option_add("*TCombobox*Listbox.foreground", TEXT)
        root.option_add("*TCombobox*Listbox.selectBackground", BORDER)
        root.option_add("*TCombobox*Listbox.selectForeground", TEXT)
    style_inputs()
    def settings():
        dialog = tk.Toplevel(root)
        dialog.title("Engine / model")
        dialog.transient(root)
        dialog.configure(bg=BG)
        dialog.grab_set()
        config = controller.get_config()
        variables = {}
        for index, (key, title) in enumerate([("backend", "Engine"), ("upstream", "Engine base URL"),
                                              ("model", "Model (blank = automatic)"), ("proxy_port", "Local capture port" if proxy else "Local capture port (portable edition only)"),
                                              ("auth_env", "API key environment variable (optional)")]):
            tk.Label(dialog, text=title, bg=BG, fg=TEXT).grid(row=index * 2, column=0, sticky="w", padx=16, pady=(10, 2))
            variables[key] = tk.StringVar(value=str(config[key]))
            if key == "backend":
                choices = tuple(k for k in backend_choices() if proxy is not None or k != "native")
                entry = ttk.Combobox(dialog, textvariable=variables[key], values=choices, state="readonly", width=54, style="Meter.TCombobox")
            else:
                entry = tk.Entry(dialog, textvariable=variables[key], width=57, bg=PANEL, fg=TEXT,
                                 insertbackground=TEXT, selectbackground=BORDER, selectforeground=TEXT)
            if key == "proxy_port" and proxy is None:entry.configure(state="disabled")
            entry.grid(row=index * 2 + 1, column=0, padx=16, sticky="ew")
        note = "vLLM / llama.cpp: poll engine metrics.\nOllama / LM Studio / native: send application requests through the capture URL.\nCapture port changes take effect after reopening this widget."
        if proxy is None:
            note = "Leave Model blank to follow Ollama and LM Studio switches.\nOllama history needs a single loaded model.\nLM Studio reports Write speed when a response finishes."
        tk.Label(dialog, text=note, bg=BG, fg=MUTED, justify="left").grid(row=10, column=0, padx=16, pady=12, sticky="w")
        def apply():
            try:
                from .config import validate_config
                value = validate_config({**config, **{k: v.get().strip() for k, v in variables.items()}})
                if proxy and value["upstream"] in (f"http://127.0.0.1:{proxy.port}", f"http://localhost:{proxy.port}"):
                    raise ValueError("The upstream must be the engine, not this widget's capture port.")
                save_config(value)
                controller.configure(value)
                dialog.destroy()
            except Exception as exc:
                messagebox.showerror(NAME, str(exc), parent=dialog)
        tk.Button(dialog, text="Save", command=apply, padx=20, bg=PANEL, fg=TEXT,
                  activebackground=BORDER, activeforeground=TEXT).grid(row=11, column=0, pady=(0, 16), sticky="e", padx=16)
    pill_button(controls, "Engine / model", settings).pack(side="left")
    def guarded(action):
        try:
            action()
        except Exception as exc:
            messagebox.showerror(NAME, str(exc), parent=root)
    above = tk.BooleanVar(value=bool(controller.get_config()["always_on_top"]))
    def change_above():
        config = {**controller.get_config(), "always_on_top": above.get()}
        save_config(config)
        root.attributes("-topmost", above.get())
        controller.update_view_settings(always_on_top=above.get())
    menu.add_checkbutton(label="Always on top", variable=above, command=lambda: guarded(change_above))
    appearance_choice = tk.StringVar(value=controller.get_config().get("appearance", "system"))
    appearance_menu = tk.Menu(menu, tearoff=False, bg=BG, fg=TEXT,
                               activebackground=PANEL, activeforeground=TEXT, selectcolor=TEXT)
    def change_appearance():
        choice = appearance_choice.get()
        save_config({**controller.get_config(), "appearance": choice})
        controller.update_view_settings(appearance=choice)
        apply_appearance()
    for label, choice in [("Follow desktop", "system"), ("Light", "light"), ("Dark (neon)", "dark")]:
        appearance_menu.add_radiobutton(label=label, variable=appearance_choice, value=choice, command=change_appearance)
    menu.add_cascade(label="Appearance", menu=appearance_menu)
    summary_choice = tk.StringVar(value=controller.get_config().get("summary_mode", "peak"))
    summary_menu = tk.Menu(menu, tearoff=False, bg=BG, fg=TEXT,
                           activebackground=PANEL, activeforeground=INK, selectcolor=TEXT)
    def change_summary():
        choice = summary_choice.get()
        try:
            save_config({**controller.get_config(), "summary_mode": choice})
            controller.update_view_settings(summary_mode=choice)
        finally:
            summary_choice.set(controller.get_config().get("summary_mode", "peak"))
    for mode in MODES:
        summary_menu.add_radiobutton(label=mode.title(), variable=summary_choice, value=mode,
                                     command=lambda: guarded(change_summary))
    menu.add_cascade(label="Session summary", menu=summary_menu)
    menu.add_command(label="Reset session", command=controller.reset_history)
    startup = tk.BooleanVar(value=shortcut_paths()[-1].exists())
    menu.add_checkbutton(label="Start at login", variable=startup, command=lambda: guarded(lambda: set_startup(startup.get())))
    menu.add_command(label="Install for this user", command=lambda: guarded(lambda: messagebox.showinfo(NAME, "Installed in " + install(), parent=root)))
    def remove():
        if messagebox.askyesno("Uninstall " + NAME, "Remove this widget, its settings and its shortcuts?", parent=root):
            def remove_integrations():
                controller.setup.restore_all()
                if controller.setup.entries or controller.setup.shortcut_entries:
                    raise RuntimeError("Some AI settings changed independently. Review Automatic setup before uninstalling.")
                uninstall()
                root.destroy()
            guarded(remove_integrations)
    menu.add_command(label="Uninstall", command=remove)
    from .package_identity import is_store_install
    if controller.setup.native_only or is_store_install():
        menu.entryconfigure("Install for this user", label="Local preview" if controller.setup.native_only else "Installed by Microsoft Store", state="disabled")
        menu.entryconfigure("Uninstall", label="Uninstall" if controller.setup.native_only else "Remove via Windows Settings > Apps", state="disabled")
        menu.entryconfigure("Start at login", state="disabled")
    from .managed_install import identity as managed_identity
    if managed_identity():
        menu.entryconfigure("Install for this user", label="Installed by Etincelles installer", state="disabled")
        menu.entryconfigure("Start at login", state="disabled")
    from . import store_updates
    updates = None
    if store_updates.is_store_product():
        def open_store(_event=None):
            guarded(store_updates.open_listing)
        # Match the subtitle's height even when Windows scales button padding.
        update_link = tk.Label(title_box, text="Update available in Microsoft Store", bg=BG, fg=READ_INK,
            borderwidth=1, highlightthickness=1, highlightbackground=BG, highlightcolor=READ_INK,
            takefocus=True, cursor="hand2", font=("Segoe UI", 8, "underline"))
        for event in ("<Button-1>", "<Return>", "<space>"):
            update_link.bind(event, open_store)
        def update_result(available, manual):
            if available is True:
                subtitle.pack_forget()
                update_link.pack(anchor="w")
            elif available is False:
                update_link.pack_forget()
                subtitle.pack(anchor="w")
            if manual:
                menu.entryconfigure(check_index, label="Check for updates", state="normal")
                if available is True:
                    if messagebox.askyesno(NAME, "An update is available. Open Microsoft Store?", parent=root):
                        open_store()
                elif available is False:
                    messagebox.showinfo(NAME, "Microsoft Store has no updates for this app right now.", parent=root)
                elif messagebox.askyesno(NAME, "Couldn’t check for updates. Open Microsoft Store?", parent=root):
                    open_store()
        updates = store_updates.UpdateTracker(shell._hwnd, update_result)
        def check_updates():
            menu.entryconfigure(check_index, label="Checking for updates…", state="disabled")
            updates.check_now()
        menu.add_command(label="Check for updates", command=check_updates)
        check_index = menu.index("end")
    menu.add_separator()
    def use_automatic():
        config = {**controller.get_config(), 'backend': 'auto', 'model': ''}
        save_config(config)
        controller.configure(config)
    menu.add_command(label='Use automatic detection', command=lambda: guarded(use_automatic))
    menu.add_command(label='Detected engines', command=lambda: messagebox.showinfo(
        'Detected engines', controller.connections_report(), parent=root))
    def automatic_setup():
        if controller.get_config().get("automatic_setup") is True:
            messagebox.showinfo("Automatic setup", controller.setup.report(), parent=root)
            return
        if controller.setup.native_only or is_store_install():
            description = ("Connect supported local AI statistics automatically?\n\n"
                "This edition reads native metrics, LM Studio events and supported Ollama desktop timings. It checks Ollama's local list of loaded models to label readings. "
                "Events/log lines may contain model text; it is processed only in memory and discarded. Only numeric timing and model identifiers are retained. "
                "You can disable it through Restore AI connections.")
        else:
            description = ("Let Token Meter connect supported local AI integrations automatically?\n\n"
                "Supported Continue Ollama connections can be updated while the widget runs, with recovery records and restoration on normal close. "
                "LM Studio native events need no client connection change.\n\n"
                "Supported llama.cpp shortcuts can enable metrics on the next engine start. Running engines are not restarted. "
                "Other settings stay unchanged. Unexpected termination may require reopening Token Meter to restore a connection.")
        enabled = messagebox.askyesno("Enable automatic setup", description, parent=root)
        config = {**controller.get_config(), "automatic_setup": enabled}
        save_config(config)
        controller.configure(config)
    def restore_setup():
        config = {**controller.get_config(), "automatic_setup": False}
        save_config(config)
        controller.configure(config)
        controller.setup.restore_all()
        messagebox.showinfo("Automatic setup", "Automatic integrations disabled. " + controller.setup.report(), parent=root)
    menu.add_command(label="Automatic setup", command=lambda: guarded(automatic_setup))
    menu.add_command(label="Restore AI connections", command=lambda: guarded(restore_setup))
    if controller.get_config().get("automatic_setup") is None:
        root.after(700, automatic_setup)
    menu.add_command(label="Connection capabilities", command=lambda: messagebox.showinfo(
        "Connection capabilities", format_report(controller.capability_report()), parent=root))
    menu.add_command(label="About readings", command=lambda: messagebox.showinfo(NAME,
        NAME + " " + __version__ + "\n\nRead = native prompt processing speed.\nWrite = native generation speed.\n"
        "Polling time is never the speed denominator. Held readings show their age.\n"
        "Each engine, server and model has separate graphs, peaks and averages.\n"
        "Switch back to resume a graph. Reset session clears every model.\n"
        "Peak is the fastest reading. Average is the mean of the session readings per dial.\n"
        "Graphs show the last 60 readings, newest on the right. Each graph scales independently from zero.\n"
        "Hover over a graph for exact speeds. Idle placeholders and prior run averages are excluded.\n"
        "Supported Ollama runners show live Write over their latest reporting interval.\n"
        "Only identified final timings count toward Ollama and LM Studio graphs and summaries.\n"
        "This tool does not log prompts, responses or API keys.", parent=root))
    menu.add_command(label="Quit", command=close_view)
    idle_display = IdleDisplay()
    limits = {"read": 5000, "write": 100}
    def draw_dial(x, label, item, color, key):
        rate = item.get("rate")
        limits[key] = limit(rate, limits[key])
        maximum = limits[key]
        cx, cy, radius = x + 115, 112, 84
        canvas.create_text(cx, 10, text=label.upper(), fill=READ_INK if key == "read" else WRITE_INK, font=dial_font("Segoe UI", 10, "bold"))
        canvas.create_arc(cx-radius, cy-radius, cx+radius, cy+radius, start=0, extent=180,
                          style="arc", outline=TRACK, width=12)
        if rate is not None:
            fraction = min(1, rate / maximum)
            extent = dial_extent(fraction)
            glow = colors["read_glow"] if key == "read" else colors["write_glow"]
            if extent:
                if theme_mode == "dark":
                    canvas.create_arc(cx-radius, cy-radius, cx+radius, cy+radius,
                        start=180-extent, extent=extent, style="arc", outline=glow, width=20)
                canvas.create_arc(cx-radius, cy-radius, cx+radius, cy+radius, start=180-extent,
                                  extent=extent, style="arc", outline=color, width=12)
            angle = math.pi * (1 - fraction)
            # Stop inside the midpoint label, including the dark theme's glow.
            tip = (cx + math.cos(angle) * 53, cy - math.sin(angle) * 53)
            if theme_mode == "dark":
                canvas.create_line(cx, cy, *tip, fill=glow, width=7)
            canvas.create_line(cx, cy, *tip, fill=color, width=3)
        canvas.create_oval(cx-5, cy-5, cx+5, cy+5, fill=color if rate is not None else MUTED, outline="")
        for value, angle in [(0, math.pi), (maximum / 2, math.pi / 2), (maximum, 0)]:
            tx, ty = cx + math.cos(angle) * 103, cy - math.sin(angle) * 66
            canvas.create_text(tx, ty + (12 if angle != math.pi / 2 else 0), text=f"{value/1000:g}k" if value >= 1000 else f"{value:g}",
                               fill=MUTED, font=dial_font("Segoe UI", 8))
        text = number(rate)
        canvas.create_text(cx, 154, text=text, fill=READ_INK if key == "read" else WRITE_INK, font=dial_font("Consolas", 25, "bold"))
        canvas.create_text(cx, 185, text="tok/s", fill=MUTED, font=dial_font("Segoe UI", 10))
        canvas.create_text(cx, 198, text=age(item), fill=MUTED, font=dial_font("Segoe UI", 8),
                           anchor="n", justify="center", width=round(235 * scale))
    charts = {}
    def draw_history(x, key, record, mode):
        tint = READ_INK if key == "read" else WRITE_INK
        line = READ if key == "read" else WRITE
        canvas.create_polygon(rounded_points(x, 233, 230, 105, 14), smooth=True,
                              splinesteps=16, fill=PANEL, outline=PANEL)
        left, right = x + 13, x + 217
        canvas.create_text(left, 250, text="Session " + mode, fill=TEXT,
                           anchor="w", font=dial_font("Segoe UI", 9, "bold"))
        canvas.create_text(right, 250, text=number(record["summary"]), fill=tint,
                           anchor="e", font=dial_font("Consolas", 12, "bold"))
        for y in (266, 286, 306):
            canvas.create_line(left, y, right, y, fill=BORDER, dash=(3, 3) if y < 306 else ())
        points = graph_points(record["rates"], left, 266, right - left, 40)
        if len(points) > 1:
            canvas.create_polygon([(left, 306), *points, (right, 306)], fill=line, stipple="gray25")
            canvas.create_line(points, fill=tint, width=2, joinstyle="round")
        if points:
            px, py = points[-1]
            canvas.create_oval(px-3, py-3, px+3, py+3, fill=tint, outline=PANEL)
        labels = history_labels(record)
        footer = [canvas.create_text(px, 322, text=label, fill=MUTED, anchor=anchor,
                                     font=dial_font("Segoe UI", 8)) for px, anchor, label in
                  [(left, "w", labels[0]), (right, "e", labels[1])]]
        charts[key] = (record, [(px * scale, py * scale) for px, py in points], footer)
    def inspect_graph(event=None):
        canvas.delete("cursor")
        for record, points, footer in charts.values():
            index = -1
            if (points and event and 261 * scale <= event.y <= 311 * scale
                    and points[0][0] - 6 * scale <= event.x <= points[-1][0] + 6 * scale):
                index = min(range(len(points)), key=lambda i: abs(points[i][0] - event.x))
                px, py = points[index]
                canvas.create_line(px, 264 * scale, px, 308 * scale, fill=MUTED, tags="cursor")
                canvas.create_oval(px-3, py-3, px+3, py+3, fill=TEXT, outline=PANEL, tags="cursor")
            for item, label in zip(footer, history_labels(record, index)):
                canvas.itemconfigure(item, text=label)
    canvas.bind("<Motion>", inspect_graph)
    canvas.bind("<Leave>", lambda _: inspect_graph())
    last_dials = None
    def paint_dials(value):
        nonlocal last_dials
        dials = tuple((value[key].get("rate"), age(value[key])) for key in ("read", "write"))
        source = (value.get("engine"), value.get("upstream"), value.get("model"))
        live = bool(value["write"].get("live"))
        dials = (dials, value["summary_mode"], value["history"], source, live)
        if dials != last_dials:
            canvas.delete("all")
            ceiling = write_limit(value["write"].get("rate"), value["history"]["write"]["rates"])
            if live and last_dials and last_dials[-2:] == (source, True):
                ceiling = max(ceiling, limits["write"])
            limits["write"] = ceiling
            draw_dial(0, "Read / prefill", value["read"], READ, "read")
            draw_dial(250, "Write / decode", value["write"], WRITE, "write")
            for x, key in ((0, "read"), (250, "write")):
                draw_history(x, key, value["history"][key], value["summary_mode"])
            canvas.scale("all", 0, 0, scale, scale)
            last_dials = dials
    def apply_appearance():
        nonlocal theme_mode, colors, BG, TEXT, INK, PANEL, MUTED, TRACK, BORDER
        nonlocal READ_INK, WRITE_INK, GREEN, GOLD, READ, WRITE, last_dials
        mode = resolved_mode(appearance_choice.get(), reader)
        if mode == theme_mode:
            return
        previous, colors = colors, palette(mode)
        theme_mode = mode
        replacements = {previous[key].lower(): colors[key] for key in
                        ("bg", "text", "muted", "panel", "track", "border")}
        def recolor(widget):
            for option in ("background", "foreground", "activebackground", "activeforeground",
                           "insertbackground", "selectbackground", "selectforeground", "selectcolor"):
                try:
                    current_color = str(widget.cget(option)).lower()
                    if current_color in replacements:
                        widget.configure(**{option: replacements[current_color]})
                except tk.TclError:
                    pass
            for child in widget.winfo_children():
                recolor(child)
        recolor(root)
        BG, TEXT, INK, PANEL, MUTED, TRACK, BORDER, READ_INK, WRITE_INK, GREEN, GOLD = (
            colors["bg"], colors["text"], colors["text"], colors["panel"], colors["muted"],
            colors["track"], colors["border"], colors["read_text"], colors["write_text"],
            colors["read"], colors["write"])
        READ, WRITE = GREEN, GOLD
        if updates:
            update_link.configure(fg=READ_INK, highlightbackground=BG, highlightcolor=READ_INK)
        for button, shape, text_item in pills:
            button.itemconfigure(shape, fill=PANEL, outline=GREEN if button.focus_get() is button else PANEL)
            button.itemconfigure(text_item, fill=INK)
        style_inputs()
        last_dials = None
        paint_dials(idle_display.apply(time.monotonic(), controller.snapshot(include_history=True)))
    def poll_appearance():
        apply_appearance()
        root.after(2000, poll_appearance)
    def set_text(variable, text):
        if variable.get() != text:
            variable.set(text)
    def refresh():
        nonlocal last_dials
        if controller.setup.removing:
            root.destroy()
            return
        if updates:
            updates.tick()
        value = idle_display.apply(time.monotonic(), controller.snapshot(include_history=True))
        paint_dials(value)
        set_text(engine, (value["engine"] or "Engine") + ("  /  Connected" if value["online"] else "  /  Waiting"))
        set_text(model, value["model"] or "Choose a model or use automatic selection")
        text = value.get("message") or f"Active {value.get('active', 0)}   Queued {value.get('queued', 0)}"
        if value.get("cache") is not None:
            text += f"   KV cache {value['cache'] * 100:.1f}%"
        set_text(status, text)
        # Connection/model messages may wrap after the borderless window is shown.
        root.update_idletasks()
        needed = (frame.winfo_reqwidth(), frame.winfo_reqheight())
        if root.state() == "normal" and (root.winfo_width(), root.winfo_height()) != needed:
            root.geometry(f"{needed[0]}x{needed[1]}")
        root.after(250, refresh)
    refresh()
    root.after(2000, poll_appearance)
    shell.show(controller.get_config())
    try:
        root.mainloop()
    finally:
        if updates:
            updates.close()
