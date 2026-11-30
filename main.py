import asyncio
from pathlib import Path
import random
import flet as ft

try:
    import flet_audio as fa

    HAS_AUDIO_PKG = True
except ImportError:
    fa = None
    HAS_AUDIO_PKG = False

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = str(BASE_DIR / "assets")

IMAGENES = [
    "uno.jpg",
    "dos.jpg",
    "tres.jpg",
    "cuatro.jpg",
    "cinco.jpg",
    "seis.jpg",
    "siete.jpg",
    "ocho.jpg",
    "nueve.jpg",
    "diez.jpg",
    "once.jpg",
    "doce.jpg",
    "trece.jpg",
]

CARD_BACK_LOGO = "logo.png"

# Imagen de fondo del menú (colócala en assets/)
MENU_BG = "menu_bg.png"

# Coloca aquí el nombre de tu imagen de fondo (dentro de assets/) para cada nivel.
# Si dejas None o "" en algún nivel, se usará el degradado morado/azul por defecto.
LEVEL_BACKGROUNDS = {
    "Easy": "nivel 1.jpg",
    "Medium": "nivel 2.jpg",
    "Hard": "nivel 3.jpg",
}

SOUND_FILES = {
    "flip": "flipchard.mp3",
    "match": "victoria.mp3",
    "mismatch": "derrota.mp3",
    "win": "Win.mp3",
    "bgm": "Musica de fantasia.mp3",
}

# level_name: (columns, pairs, max_mana) -> maná duplicado por nivel
LEVELS = {
    "Easy": (4, 6, 16),
    "Medium": (4, 8, 14),
    "Hard": (6, 12, 12),
}

# Cartas más grandes
CARD_WIDTH = 128
CARD_HEIGHT = 172


async def main(page: ft.Page):
    page.title = "Neural Magic"
    page.padding = 0
    page.window.width = 680
    page.window.height = 980
    page.bgcolor = "#0D0628"

    initial_max_mana = LEVELS["Medium"][2]
    game = {
        "level": "Medium",
        "first": None,
        "locked": False,
        "moves": 0,
        "pairs": 0,
        "total": 8,
        "mana": initial_max_mana,
        "max_mana": initial_max_mana,
        "sec": 0,
        "started": False,
        "finished": False,
        "lost": False,
        "round": 0,
        "muted": False,
        "bgm_playing": False,
        "records": {},
    }

    # ---------- Audio Players ----------
    players = {}
    if HAS_AUDIO_PKG:
        for key, filename in SOUND_FILES.items():
            audio_path = BASE_DIR / "assets" / filename
            if not audio_path.exists():
                print(f"[Audio] Archivo no encontrado: {audio_path}")
            kwargs = {"src": filename, "autoplay": False}
            if key == "bgm" and hasattr(fa, "ReleaseMode"):
                kwargs["release_mode"] = fa.ReleaseMode.LOOP
            audio_ctrl = fa.Audio(**kwargs)
            players[key] = audio_ctrl
            page.services.append(audio_ctrl)

    async def _play_async(ctrl, restart: bool = True):
        try:
            if restart:
                await ctrl.seek(0)
            await ctrl.play()
        except Exception as ex:
            print(f"[Audio] Error al reproducir: {ex}")

    async def _pause_async(ctrl):
        try:
            await ctrl.pause()
        except Exception as ex:
            print(f"[Audio] Error al pausar: {ex}")

    def play_sound(key: str):
        if game["muted"] or not HAS_AUDIO_PKG:
            return
        ctrl = players.get(key)
        if ctrl is not None:
            page.run_task(_play_async, ctrl, True)

    def start_bgm():
        if game["muted"] or not HAS_AUDIO_PKG:
            return
        bgm = players.get("bgm")
        if bgm is not None and not game["bgm_playing"]:
            game["bgm_playing"] = True
            page.run_task(_play_async, bgm, False)

    def pause_bgm():
        bgm = players.get("bgm")
        if bgm is not None and game["bgm_playing"]:
            game["bgm_playing"] = False
            page.run_task(_pause_async, bgm)

    def stop_bgm():
        bgm = players.get("bgm")
        if bgm is not None:
            game["bgm_playing"] = False
            page.run_task(_pause_async, bgm)

    # ---------- UI Elements ----------
    header = ft.Row(
        alignment=ft.MainAxisAlignment.CENTER,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=12,
        controls=[
            ft.Container(
                padding=8,
                border_radius=30,
                bgcolor="#263B82F6",
                border=ft.Border.all(1.5, "#60A5FA"),
                shadow=ft.BoxShadow(blur_radius=15, color="#803B82F6"),
                content=ft.Icon(ft.Icons.PSYCHOLOGY, size=34, color="#67E8F9"),
            ),
            ft.Text(
                "Neural Magic",
                size=34,
                weight=ft.FontWeight.W_900,
                color="#FACC15",
                style=ft.TextStyle(
                    shadow=ft.BoxShadow(
                        blur_radius=12,
                        color="#B45309",
                        offset=ft.Offset(0, 3),
                    )
                ),
            ),
            ft.Container(
                padding=8,
                border_radius=12,
                bgcolor="#26A855F7",
                border=ft.Border.all(1.5, "#C084FC"),
                shadow=ft.BoxShadow(blur_radius=15, color="#80A855F7"),
                content=ft.Icon(ft.Icons.AUTO_AWESOME, size=28, color="#FDE047"),
            ),
        ],
    )

    moves_txt = ft.Text(size=14, color=ft.Colors.WHITE, weight=ft.FontWeight.W_600)
    pairs_txt = ft.Text(size=14, color=ft.Colors.WHITE, weight=ft.FontWeight.W_600)
    mana_txt = ft.Text(size=14, color="#67E8F9", weight=ft.FontWeight.W_600)
    time_txt = ft.Text(size=14, color=ft.Colors.WHITE, weight=ft.FontWeight.W_600)
    record_txt = ft.Text(size=13, color="#E2E8F0", weight=ft.FontWeight.W_500)

    banner_txt = ft.Text(
        "Find all the pairs before Mana runs out!",
        size=15,
        weight=ft.FontWeight.BOLD,
        color=ft.Colors.WHITE,
        text_align=ft.TextAlign.CENTER,
    )

    sound_icon = ft.Icon(ft.Icons.VOLUME_UP, size=22, color=ft.Colors.WHITE)

    board = ft.Column(spacing=12, horizontal_alignment=ft.CrossAxisAlignment.CENTER)
    chips = {}

    # Fondo de pantalla dinámico, alineado y animado por nivel
    bg_image = ft.Image(
        src="",
        fit=ft.BoxFit.COVER,
        opacity=0.58,
        visible=False,
        expand=True,
    )

    bg_motion = ft.Container(
        left=0,
        top=0,
        right=0,
        bottom=0,
        scale=1.08,
        offset=ft.Offset(0, 0),
        animate_scale=ft.Animation(
            duration=3600, curve=ft.AnimationCurve.EASE_IN_OUT
        ),
        animate_offset=ft.Animation(
            duration=3600, curve=ft.AnimationCurve.EASE_IN_OUT
        ),
        content=bg_image,
    )

    bg_tint = ft.Container(
        left=0,
        top=0,
        right=0,
        bottom=0,
        visible=False,
        gradient=ft.LinearGradient(
            begin=ft.Alignment.TOP_CENTER,
            end=ft.Alignment.BOTTOM_CENTER,
            colors=["#59090418", "#331E1B4B", "#73090418"],
        ),
    )

    default_gradient = ft.RadialGradient(
        center=ft.Alignment(0, -0.1),
        radius=1.3,
        colors=["#3B0764", "#1E1B4B", "#0F172A", "#090418"],
    )

    bg_layer = ft.Container(
        left=0,
        top=0,
        right=0,
        bottom=0,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        gradient=default_gradient,
        content=ft.Stack(
            controls=[
                bg_motion,
                bg_tint,
            ]
        ),
    )

    def apply_level_background(level_name: str):
        bg_file = LEVEL_BACKGROUNDS.get(level_name)
        bg_motion.scale = 1.08
        bg_motion.offset = ft.Offset(0, 0)
        if bg_file:
            bg_image.src = bg_file
            bg_image.visible = True
            bg_tint.visible = True
            bg_layer.gradient = None
            bg_layer.bgcolor = "#090418"
        else:
            bg_image.visible = False
            bg_tint.visible = False
            bg_layer.gradient = default_gradient

    def format_time(sec):
        return f"{sec // 60:02d}:{sec % 60:02d}"

    def update_info():
        moves_txt.value = f"Moves: {game['moves']}"
        pairs_txt.value = f"Pairs: {game['pairs']}/{game['total']}"
        mana_txt.value = f"Mana: {game['mana']}/{game['max_mana']}"
        mana_txt.color = "#FCA5A5" if game["mana"] <= 4 else "#67E8F9"
        time_txt.value = f"Time: {format_time(game['sec'])}"
        best = game["records"].get(game["level"])
        record_txt.value = (
            f"Record ({game['level']}): {best[0]} moves in {format_time(best[1])}"
            if best
            else f"No record yet in {game['level']}"
        )

    def build_card_back(logo_box_size: float):
        logo_path = BASE_DIR / "assets" / CARD_BACK_LOGO
        img_size = max(28, logo_box_size - 10)

        if logo_path.exists():
            back_visual = ft.Image(
                src=CARD_BACK_LOGO,
                width=img_size,
                height=img_size,
                fit=ft.BoxFit.CONTAIN,
            )
        else:
            print(f"[Imagen] Logo no encontrado en: {logo_path}")
            back_visual = ft.Icon(
                ft.Icons.AUTO_AWESOME,
                size=img_size * 0.65,
                color="#FACC15",
            )

        return ft.Container(
            width=logo_box_size,
            height=logo_box_size,
            border_radius=logo_box_size / 2,
            bgcolor="#1E1B4B",
            border=ft.Border.all(2, "#FACC15"),
            padding=4,
            alignment=ft.Alignment.CENTER,
            shadow=ft.BoxShadow(
                blur_radius=12,
                color="#99000000",
                offset=ft.Offset(0, 3),
            ),
            content=back_visual,
        )

    def paint_card(card):
        ctl = card["ctl"]
        w = card["w"]
        h = card["h"]

        if card["matched"]:
            ctl.gradient = None
            ctl.bgcolor = "#DCFCE7"
            ctl.border = ft.Border.all(3, "#4ADE80")
            ctl.content = ft.Image(
                src=card["value"],
                width=w - 10,
                height=h - 10,
                fit=ft.BoxFit.CONTAIN,
                border_radius=10,
            )
            ctl.shadow = ft.BoxShadow(
                blur_radius=18,
                color="#E64ADE80",
                offset=ft.Offset(0, 0),
            )
        elif card["flipped"]:
            ctl.gradient = None
            ctl.bgcolor = "#FEF3C7"
            ctl.border = ft.Border.all(3, "#FACC15")
            ctl.content = ft.Image(
                src=card["value"],
                width=w - 10,
                height=h - 10,
                fit=ft.BoxFit.CONTAIN,
                border_radius=10,
            )
            ctl.shadow = ft.BoxShadow(
                blur_radius=14,
                color="#B3FACC15",
                offset=ft.Offset(0, 3),
            )
        else:
            logo_box_size = min(w - 18, h - 28, 86)
            ctl.bgcolor = None
            ctl.border = ft.Border.all(2.5, "#FDE047")
            ctl.gradient = ft.LinearGradient(
                begin=ft.Alignment.TOP_CENTER,
                end=ft.Alignment.BOTTOM_CENTER,
                colors=["#2563EB", "#4F46E5", "#6D28D9"],
            )
            ctl.content = build_card_back(logo_box_size)
            ctl.shadow = ft.BoxShadow(
                blur_radius=10,
                color="#99000000",
                offset=ft.Offset(0, 4),
            )

    async def animate_flip(card, show_front: bool):
        ctl = card["ctl"]
        ctl.scale = 0.86
        ctl.opacity = 0.75
        page.update()
        await asyncio.sleep(0.09)

        card["flipped"] = show_front
        paint_card(card)
        ctl.scale = 1.04
        ctl.opacity = 1.0
        page.update()
        await asyncio.sleep(0.11)

        ctl.scale = 1.0
        page.update()

    async def animate_match(first, second):
        for c in (first, second):
            c["ctl"].scale = 1.12
        page.update()
        await asyncio.sleep(0.16)
        for c in (first, second):
            c["ctl"].scale = 1.0
        page.update()

    async def animate_mismatch(first, second):
        for c in (first, second):
            c["ctl"].scale = 0.94
        page.update()
        await asyncio.sleep(0.12)
        for c in (first, second):
            c["ctl"].scale = 1.0
        page.update()

    def finish_game():
        game["finished"] = True
        stop_bgm()
        play_sound("win")
        level = game["level"]
        current = (game["moves"], game["sec"])
        previous = game["records"].get(level)
        text = f"You Won! {game['moves']} Moves in {format_time(game['sec'])}"
        if previous is None or current < previous:
            game["records"][level] = current
            text += " — New Record!"
        banner_txt.value = text
        banner_txt.color = "#FDE047"

    def lose_game():
        game["lost"] = True
        game["finished"] = True
        game["locked"] = True
        stop_bgm()
        play_sound("mismatch")
        banner_txt.value = (
            f"Out of Mana! Spell collapsed after {game['pairs']}/{game['total']} pairs."
        )
        banner_txt.color = "#FCA5A5"

    def create_handler(card):
        async def on_click(e):
            if (
                game["locked"]
                or game["finished"]
                or game["lost"]
                or card["flipped"]
                or card["matched"]
            ):
                return

            game["locked"] = True
            game["started"] = True
            start_bgm()

            play_sound("flip")
            await animate_flip(card, True)

            if game["first"] is None:
                game["first"] = card
                game["locked"] = False
                return

            first = game["first"]
            game["first"] = None
            game["moves"] += 1

            if first["value"] == card["value"]:
                first["matched"] = card["matched"] = True
                game["pairs"] += 1
                paint_card(first)
                paint_card(card)
                play_sound("match")
                await animate_match(first, card)
                if game["pairs"] == game["total"]:
                    finish_game()
                game["locked"] = False
            else:
                game["mana"] = max(0, game["mana"] - 1)
                current_round = game["round"]
                update_info()
                play_sound("mismatch")
                await animate_mismatch(first, card)
                if game["mana"] <= 0:
                    lose_game()
                    update_info()
                    page.update()
                    return
                await asyncio.sleep(0.65)
                if current_round != game["round"]:
                    return
                await animate_flip(first, False)
                await animate_flip(card, False)
                game["locked"] = False

            update_info()
            page.update()

        return on_click

    def toggle_mute(e):
        game["muted"] = not game["muted"]
        sound_icon.name = ft.Icons.VOLUME_OFF if game["muted"] else ft.Icons.VOLUME_UP
        sound_icon.color = "#FCA5A5" if game["muted"] else ft.Colors.WHITE
        if game["muted"]:
            pause_bgm()
        elif not game["finished"]:
            start_bgm()
        page.update()

    def paint_chips():
        for name, chip in chips.items():
            active = game["level"] == name
            if active:
                chip.bgcolor = None
                chip.gradient = ft.LinearGradient(
                    begin=ft.Alignment.TOP_CENTER,
                    end=ft.Alignment.BOTTOM_CENTER,
                    colors=["#FDE047", "#F59E0B"],
                )
                chip.border = ft.Border.all(1.5, "#FEF08A")
                chip.shadow = ft.BoxShadow(blur_radius=12, color="#99F59E0B")
                chip.content.color = "#1E1B4B"
            else:
                chip.gradient = None
                chip.bgcolor = "#661E1B4B"
                chip.border = ft.Border.all(1.5, "#60A5FA")
                chip.shadow = None
                chip.content.color = ft.Colors.WHITE

    def new_game(e=None):
        apply_level_background(game["level"])
        cols, pairs, max_mana = LEVELS[game["level"]]
        game.update(
            first=None,
            locked=False,
            moves=0,
            pairs=0,
            total=pairs,
            mana=max_mana,
            max_mana=max_mana,
            sec=0,
            started=False,
            finished=False,
            lost=False,
        )
        game["round"] += 1
        banner_txt.value = "Find all the pairs before Mana runs out!"
        banner_txt.color = ft.Colors.WHITE

        values = random.sample(IMAGENES, pairs) * 2
        random.shuffle(values)

        w = 96 if cols == 6 else CARD_WIDTH
        h = 132 if cols == 6 else CARD_HEIGHT

        cards = []
        for val in values:
            card = {
                "value": val,
                "flipped": False,
                "matched": False,
                "w": w,
                "h": h,
            }
            card["ctl"] = ft.Container(
                width=w,
                height=h,
                border_radius=14,
                alignment=ft.Alignment.CENTER,
                scale=1.0,
                opacity=1.0,
                animate_scale=ft.Animation(
                    duration=180, curve=ft.AnimationCurve.EASE_OUT
                ),
                animate_opacity=ft.Animation(
                    duration=160, curve=ft.AnimationCurve.EASE_IN_OUT
                ),
                on_click=create_handler(card),
            )
            paint_card(card)
            cards.append(card)

        board.controls = [
            ft.Row(
                [c["ctl"] for c in cards[i : i + cols]],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=10 if cols == 6 else 14,
            )
            for i in range(0, len(cards), cols)
        ]
        paint_chips()
        update_info()
        start_bgm()
        page.update()

    def select_level(name):
        def on_click(e):
            game["level"] = name
            new_game()

        return on_click

    for name in LEVELS:
        chips[name] = ft.Container(
            content=ft.Text(name, size=14, weight=ft.FontWeight.BOLD),
            padding=ft.Padding.symmetric(horizontal=22, vertical=8),
            border_radius=20,
            on_click=select_level(name),
        )

    stats_bar = ft.Container(
        padding=ft.Padding.symmetric(horizontal=18, vertical=8),
        border_radius=25,
        bgcolor="#80130C33",
        border=ft.Border.all(1.2, "#6366F1"),
        shadow=ft.BoxShadow(blur_radius=10, color="#404F46E5"),
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=14,
            tight=True,
            controls=[
                ft.Row(
                    spacing=5,
                    controls=[
                        ft.Icon(ft.Icons.SWAP_HORIZ, size=18, color="#38BDF8"),
                        moves_txt,
                    ],
                ),
                ft.Row(
                    spacing=5,
                    controls=[
                        ft.Icon(ft.Icons.STAR, size=18, color="#C084FC"),
                        pairs_txt,
                    ],
                ),
                ft.Row(
                    spacing=5,
                    controls=[
                        ft.Icon(ft.Icons.BOLT, size=18, color="#22D3EE"),
                        mana_txt,
                    ],
                ),
                ft.Row(
                    spacing=5,
                    controls=[
                        ft.Icon(ft.Icons.ACCESS_TIME, size=18, color="#E2E8F0"),
                        time_txt,
                    ],
                ),
            ],
        ),
    )

    record_bar = ft.Row(
        alignment=ft.MainAxisAlignment.CENTER,
        spacing=10,
        controls=[
            ft.Container(width=35, height=1, bgcolor="#6366F1"),
            ft.Icon(ft.Icons.STAR, size=16, color="#FACC15"),
            record_txt,
            ft.Icon(ft.Icons.STAR, size=16, color="#FACC15"),
            ft.Container(width=35, height=1, bgcolor="#6366F1"),
        ],
    )

    bottom_bar = ft.Row(
        alignment=ft.MainAxisAlignment.CENTER,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=12,
        controls=[
            ft.Container(
                padding=ft.Padding.symmetric(horizontal=22, vertical=10),
                border_radius=25,
                bgcolor="#991E1B4B",
                border=ft.Border.all(1.5, "#818CF8"),
                shadow=ft.BoxShadow(blur_radius=12, color="#664F46E5"),
                content=ft.Row(
                    spacing=10,
                    tight=True,
                    controls=[
                        ft.Icon(ft.Icons.EMOJI_EVENTS, size=22, color="#FACC15"),
                        banner_txt,
                    ],
                ),
            ),
            ft.Container(
                width=44,
                height=44,
                border_radius=22,
                bgcolor="#991E1B4B",
                border=ft.Border.all(1.5, "#93C5FD"),
                shadow=ft.BoxShadow(blur_radius=10, color="#663B82F6"),
                alignment=ft.Alignment.CENTER,
                tooltip="Mute / Unmute Sound",
                on_click=toggle_mute,
                content=sound_icon,
            ),
            ft.Container(
                width=44,
                height=44,
                border_radius=22,
                bgcolor="#991E1B4B",
                border=ft.Border.all(1.5, "#93C5FD"),
                shadow=ft.BoxShadow(blur_radius=10, color="#663B82F6"),
                alignment=ft.Alignment.CENTER,
                tooltip="New Game",
                on_click=new_game,
                content=ft.Icon(ft.Icons.REFRESH, size=22, color=ft.Colors.WHITE),
            ),
            ft.Container(
                width=44,
                height=44,
                border_radius=22,
                bgcolor="#991E1B4B",
                border=ft.Border.all(1.5, "#93C5FD"),
                shadow=ft.BoxShadow(blur_radius=10, color="#663B82F6"),
                alignment=ft.Alignment.CENTER,
                tooltip="Main Menu",
                on_click=lambda e: show_menu(),
                content=ft.Icon(ft.Icons.HOME, size=22, color=ft.Colors.WHITE),
            ),
        ],
    )

    game_scroll = ft.Container(
        left=0,
        top=0,
        right=0,
        bottom=0,
        padding=ft.Padding.symmetric(horizontal=16, vertical=18),
        content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=18,
            scroll=ft.ScrollMode.AUTO,
            controls=[
                ft.Column(
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=10,
                    controls=[
                        header,
                        ft.Row(
                            list(chips.values()),
                            alignment=ft.MainAxisAlignment.CENTER,
                            spacing=12,
                        ),
                        stats_bar,
                        record_bar,
                    ],
                ),
                board,
                bottom_bar,
            ],
        ),
    )

    main_container = ft.Stack(
        left=0,
        top=0,
        right=0,
        bottom=0,
        controls=[
            bg_layer,
            game_scroll,
        ],
    )

    # ---------- Menú principal ----------
    DESIGN_W, DESIGN_H = 564, 423

    def stone_btn(text, on_click):
        return ft.Container(
            padding=ft.Padding.symmetric(horizontal=26, vertical=10),
            border_radius=12,
            gradient=ft.LinearGradient(
                begin=ft.Alignment.TOP_CENTER,
                end=ft.Alignment.BOTTOM_CENTER,
                colors=["#7A6A58", "#4A3E34"],
            ),
            border=ft.Border.all(2, "#241D17"),
            on_click=on_click,
            content=ft.Text(
                text, size=16, weight=ft.FontWeight.BOLD, color="#E2D6BB"
            ),
        )

    modal_box = ft.Container(
        width=320,
        padding=22,
        border_radius=16,
        gradient=ft.LinearGradient(
            begin=ft.Alignment.TOP_CENTER,
            end=ft.Alignment.BOTTOM_CENTER,
            colors=["#0F2B3A", "#071A24"],
        ),
        border=ft.Border.all(3, "#7D8A96"),
        shadow=ft.BoxShadow(blur_radius=24, color="#803FE08A"),
    )
    modal_layer = ft.Container(
        left=0,
        top=0,
        right=0,
        bottom=0,
        bgcolor="#B2020A0D",
        alignment=ft.Alignment.CENTER,
        visible=False,
        content=modal_box,
    )

    def open_modal(title, *controls):
        modal_box.content = ft.Column(
            tight=True,
            spacing=14,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Text(
                    title, size=22, weight=ft.FontWeight.W_800, color="#8CF0A8"
                ),
                *controls,
            ],
        )
        modal_layer.visible = True
        page.update()

    def close_modal(e=None):
        modal_layer.visible = False
        page.update()

    def start_level(name=None):
        if name:
            game["level"] = name
        modal_layer.visible = False
        menu_layer.visible = False
        new_game()

    def show_menu():
        game["started"] = False
        menu_layer.visible = True
        if not game["finished"]:
            start_bgm()
        page.update()

    def open_levels():
        open_modal(
            "Free play",
            ft.Text("Choose a difficulty", size=14, color="#E2D6BB"),
            *[
                stone_btn(
                    f"{name} · {pairs * 2} cards · {max_m} Mana",
                    lambda e, n=name: start_level(n),
                )
                for name, (cols, pairs, max_m) in LEVELS.items()
            ],
            stone_btn("Back", close_modal),
        )

    def open_options():
        open_modal(
            "Options",
            ft.Row(
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=12,
                controls=[
                    ft.Text("Sound", size=17, color="#E2D6BB"),
                    ft.Switch(
                        value=not game["muted"],
                        active_color="#4ADE80",
                        on_change=toggle_mute,
                    ),
                ],
            ),
            stone_btn("Close", close_modal),
        )

    async def quit_app(e=None):
        try:
            result = page.window.destroy()
            if asyncio.iscoroutine(result):
                await result
        except Exception as ex:
            print(f"[Ventana] No se pudo cerrar: {ex}")

    def ask_exit():
        open_modal(
            "Quit the game?",
            ft.Row(
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=12,
                controls=[
                    stone_btn("Stay", close_modal),
                    stone_btn("Quit", quit_app),
                ],
            ),
        )

    def hit_hover(e):
        e.control.bgcolor = "#2878FFAA" if str(e.data).lower() == "true" else None
        e.control.update()

    def make_hit(label, handler):
        def on_click(e):
            play_sound("flip")
            handler()

        return ft.Container(
            tooltip=label,
            on_click=on_click,
            on_hover=hit_hover,
        )

    hit_defs = [
        (make_hit("Play", start_level), 320, 137, 120, 50, True),
        (make_hit("Free play", open_levels), 298, 197, 162, 44, False),
        (make_hit("Options", open_options), 305, 245, 148, 44, False),
        (make_hit("Exit", ask_exit), 305, 293, 148, 46, False),
    ]

    menu_img = ft.Image(src=MENU_BG, width=650, height=488, fit=ft.BoxFit.FILL)

    drift = ft.Container(
        left=0,
        top=0,
        right=0,
        bottom=0,
        scale=1.04,
        offset=ft.Offset(0, 0),
        animate_scale=ft.Animation(
            duration=3000, curve=ft.AnimationCurve.EASE_IN_OUT
        ),
        animate_offset=ft.Animation(
            duration=3000, curve=ft.AnimationCurve.EASE_IN_OUT
        ),
        content=ft.Stack(
            controls=[menu_img, *[d[0] for d in hit_defs]]
        ),
    )

    flies = []
    for _ in range(16):
        r = random.choice([3, 4, 5])
        flies.append(
            ft.Container(
                width=r,
                height=r,
                border_radius=r,
                left=0,
                top=0,
                bgcolor="#F4FFD8",
                opacity=0.6,
                shadow=ft.BoxShadow(
                    blur_radius=10, spread_radius=1, color="#D6FFD0"
                ),
                animate_position=ft.Animation(
                    duration=3000, curve=ft.AnimationCurve.EASE_IN_OUT
                ),
                animate_opacity=ft.Animation(
                    duration=1500, curve=ft.AnimationCurve.EASE_IN_OUT
                ),
            )
        )

    stage = ft.Container(
        width=650,
        height=488,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        content=ft.Stack(controls=[drift, *flies]),
    )

    menu_layer = ft.Container(
        left=0,
        top=0,
        right=0,
        bottom=0,
        bgcolor="#050F12",
        content=ft.Stack(
            controls=[
                ft.Container(
                    left=0,
                    top=0,
                    right=0,
                    bottom=0,
                    content=ft.Image(src=MENU_BG, fit=ft.BoxFit.COVER),
                ),
                ft.Container(
                    left=0, top=0, right=0, bottom=0, bgcolor="#C8050F12"
                ),
                ft.Container(
                    left=0,
                    top=0,
                    right=0,
                    bottom=0,
                    alignment=ft.Alignment.CENTER,
                    content=stage,
                ),
                modal_layer,
            ]
        ),
    )

    def stage_size():
        pw = page.width or 680
        ph = page.height or 980
        sw = min(pw, ph * DESIGN_W / DESIGN_H)
        return sw, sw * DESIGN_H / DESIGN_W

    def layout_menu(e=None):
        sw, sh = stage_size()
        s = sw / DESIGN_W
        stage.width, stage.height = sw, sh
        menu_img.width, menu_img.height = sw, sh
        for ctl, x, y, w, h, oval in hit_defs:
            ctl.left, ctl.top = x * s, y * s
            ctl.width, ctl.height = w * s, h * s
            ctl.border_radius = (h * s / 2) if oval else 10 * s
        for f in flies:
            f.left = random.uniform(0, sw)
            f.top = random.uniform(0, sh)
        page.update()

    page.on_resize = layout_menu

    async def ambient():
        t = 0
        while True:
            await asyncio.sleep(3)
            if not menu_layer.visible:
                continue
            t += 1
            sw, sh = stage_size()
            odd = t % 2 == 1
            drift.scale = 1.06 if odd else 1.035
            drift.offset = (
                ft.Offset(0.01, 0.005) if odd else ft.Offset(-0.01, -0.005)
            )
            for f in flies:
                f.left = min(max(f.left + random.uniform(-70, 70), 0), sw)
                f.top = min(max(f.top + random.uniform(-50, 50), 0), sh)
                f.opacity = random.choice([0.2, 0.6, 1.0])
            page.update()

    async def level_ambient():
        step = 0
        while True:
            await asyncio.sleep(3.6)
            if menu_layer.visible or not bg_image.visible:
                continue
            step += 1
            sway = step % 2 == 1
            bg_motion.scale = 1.11 if sway else 1.07
            bg_motion.offset = (
                ft.Offset(0.012, -0.008) if sway else ft.Offset(-0.012, 0.008)
            )
            page.update()

    page.add(ft.Stack(expand=True, controls=[main_container, menu_layer]))
    new_game()
    layout_menu()
    start_bgm()
    page.run_task(ambient)
    page.run_task(level_ambient)

    async def timer():
        while True:
            await asyncio.sleep(1)
            if game["started"] and not game["finished"]:
                game["sec"] += 1
                time_txt.value = f"Time: {format_time(game['sec'])}"
                page.update()

    page.run_task(timer)


ft.run(main, assets_dir=ASSETS_DIR)