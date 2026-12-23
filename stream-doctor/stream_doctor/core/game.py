"""Decides which program is the game."""

from dataclasses import dataclass

# Programs that can fill a screen without being a game.
NOT_GAMES = frozenset(
    {
        # Windows
        "applicationframehost.exe",
        "explorer.exe",
        "lockapp.exe",
        "mstsc.exe",
        "screenclippinghost.exe",
        "searchhost.exe",
        "shellexperiencehost.exe",
        "snippingtool.exe",
        "startmenuexperiencehost.exe",
        "textinputhost.exe",
        "windowsterminal.exe",
        # Browsers
        "brave.exe",
        "chrome.exe",
        "firefox.exe",
        "msedge.exe",
        "opera.exe",
        "vivaldi.exe",
        # Video and slides
        "kodi.exe",
        "microsoft.media.player.exe",
        "mpc-be64.exe",
        "mpc-hc64.exe",
        "mpv.exe",
        "potplayermini64.exe",
        "powerpnt.exe",
        "spotify.exe",
        "vlc.exe",
        "wmplayer.exe",
        # Launchers, overlays and recorders
        "gamebar.exe",
        "nvidia app.exe",
        "nvidia overlay.exe",
        "nvidia share.exe",
        "obs64.exe",
        "steam.exe",
        "steamwebhelper.exe",
    }
)


@dataclass(frozen=True)
class Window:
    """The window you are using."""

    pid: int
    app: str
    full_screen: bool


class GameFinder:
    """The game is the last one you used. It stays that while you look at another window."""

    def __init__(self):
        self._game = None

    def update(self, window, names, windowed_games):
        """`names` are the running programs, {pid: exe}. Returns the game's window, or None."""
        if window and _is_game(window, windowed_games):
            self._game = window
        elif self._game and names.get(self._game.pid) != self._game.app:  # it was closed
            self._game = None
        return self._game


def _is_game(window, windowed_games):
    name = window.app.lower()
    return name in windowed_games or (window.full_screen and name not in NOT_GAMES)
