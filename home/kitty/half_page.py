from kittens.tui.handler import result_handler


def main(args):
    pass


@result_handler(no_ui=True)
def handle_result(args, result, target_window_id, boss):
    window = boss.window_id_map[target_window_id]
    key = args[1]
    if window.screen.is_main_linebuf():
        window.finish_scroll_animation()
        window.screen.scroll(max(1, window.screen.lines // 2), key == "page_up")
    else:
        window.send_key(key)
