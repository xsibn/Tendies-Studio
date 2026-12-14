"""App chrome palettes. Project media and exported colors use their own values."""
import re

from PyQt6.QtGui import QColor, QPalette


DEFAULT = 'lavender'
THEMES = {
    'lavender': 'Лавандовая',
    'graphite': 'Графит',
    'ocean': 'Океан',
    'amber': 'Янтарь',
}

# Shared roles for the stylesheet and painted panels.
ROLES = {
    'window': ('#171820', '#191b24', '#14151e'),
    'canvas': ('#111219', '#0d0e15', '#101116', '#101117'),
    'panel': ('#1e202a', '#242531', '#222430', '#20212d', '#292a32', '#282435'),
    'control': ('#272936',),
    'border': ('#30323e', '#393b4a', '#424252', '#323440', '#2a2d3d', '#2b2e3d', '#393747'),
    'text': ('#e8e7ef', '#eeeaf6', '#ded8eb', '#ddd6ed'),
    'muted': ('#a8a6bb', '#a9a9bd', '#777483', '#777187'),
    'disabled': ('#777681',),
    'selected': ('#423952', '#342d43', '#352d45', '#453958', '#383547'),
    'accent': ('#b4a7d6', '#c9b9ef', '#c8b4ef', '#a99acb', '#c7b5ee', '#bfa7ed',
               '#d2bff4', '#d7a8ef', '#cfb6ff', '#e5d7ff', '#d6baff', '#cfb6ef'),
    'accent_text': ('#e4d9ff', '#f5edff', '#e6d9ff', '#f6e8ff', '#d9c8ff'),
    'accent_ink': ('#171421',),
    'accent_muted': ('#73628e', '#59536b', '#8f80b4', '#9e91ba', '#807194', '#77678f'),
    'guide': ('#829bdf', '#6f9fd5'),
    'video': ('#546986',),
}
PALETTES = {
    'graphite': dict(
        window='#18191b', canvas='#111214', panel='#222427', control='#2c2e32',
        border='#3f4247', text='#f0f1f3', muted='#b5b8bf', disabled='#868a91',
        selected='#3b3e44', accent='#c5cad2', accent_text='#f6f7f8', accent_ink='#16181b',
        accent_muted='#858c98', guide='#aab4c3', video='#4f5867',
    ),
    'ocean': dict(
        window='#141e2b', canvas='#0d1620', panel='#1a2a3a', control='#24374a',
        border='#375069', text='#eaf4fc', muted='#abc1d5', disabled='#8296aa',
        selected='#24465b', accent='#79d0f0', accent_text='#d7f4ff', accent_ink='#102331',
        accent_muted='#528cab', guide='#a0bad9', video='#315c76',
    ),
    'amber': dict(
        window='#211d19', canvas='#171411', panel='#2d261f', control='#392e25',
        border='#54453a', text='#f8eee3', muted='#c5b19d', disabled='#97887b',
        selected='#4f3929', accent='#f3be80', accent_text='#ffe2bd', accent_ink='#2a1c12',
        accent_muted='#a47b58', guide='#c8ad83', video='#715339',
    ),
}

_ROLE_BY_COLOR = {value: role for role, values in ROLES.items() for value in values}
_HEX = re.compile('#[0-9a-fA-F]{6}')
_current = DEFAULT


def value(hex_color):
    return PALETTES.get(_current, {}).get(_ROLE_BY_COLOR.get(hex_color), hex_color)


def color(hex_color):
    return QColor(value(hex_color))


def apply(app, stylesheet, theme):
    global _current
    _current = theme if theme in THEMES else DEFAULT
    palette = QPalette(app.palette())
    for name, hex_color in {
        'Window': '#171820', 'Base': '#191b24', 'AlternateBase': '#1e202a',
        'Button': '#272936', 'Text': '#e8e7ef', 'WindowText': '#e8e7ef',
        'ButtonText': '#eeeaf6', 'Highlight': '#423952', 'HighlightedText': '#f5edff',
        'ToolTipBase': '#272936', 'ToolTipText': '#eeeaf6',
    }.items():
        palette.setColor(getattr(QPalette.ColorRole,name),color(hex_color))
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText, QPalette.ColorRole.WindowText):
        palette.setColor(QPalette.ColorGroup.Disabled,role,color('#777681'))
    app.setPalette(palette)
    app.setStyleSheet(_HEX.sub(lambda match:value(match.group()),stylesheet))
    return _current
