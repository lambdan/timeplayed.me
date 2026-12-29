from tpbackend.globals import timeplayed_url


def game_url(game_id) -> str:
    return f"{timeplayed_url()}/game/{game_id}"
