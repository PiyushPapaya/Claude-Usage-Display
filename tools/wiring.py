"""Draws site/wiring.svg: python tools/wiring.py"""

from pathlib import Path

WIRES = [("GND", "#24282d", "GND"), ("VCC", "#c62a24", "3V3"), ("SCL", "#d79a00", "D1"), ("SDA", "#1f7a4a", "D2")]
BOARD_PINS = ["D0", "D1", "D2", "D3", "D4", "3V3", "GND", "D5", "D6", "D7", "D8", "RX", "TX", "GND", "3V3"]
FIRST, STEP = 92, 23


def pin_y(name):
    return FIRST + BOARD_PINS.index(name) * STEP


out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 860 470" role="img" font-weight="600" ',
       'font-family="Archivo, Segoe UI, Helvetica, Arial, sans-serif">',
       "<title>Wiring: GND to GND, VCC to 3V3, SCL to D1, SDA to D2</title>",
       '<rect width="860" height="470" rx="8" fill="#f4f6f7"/>',
       # NodeMCU, seen from above with the USB socket at the bottom.
       '<rect x="70" y="30" width="190" height="410" rx="8" fill="#20252b"/>',
       '<rect x="105" y="42" width="110" height="112" rx="3" fill="#aab2ba"/>',
       '<text x="160" y="104" text-anchor="middle" font-size="16" fill="#20252b">ESP8266</text>',
       '<text x="150" y="250" text-anchor="middle" font-size="19" fill="#f4f6f7">NodeMCU</text>',
       '<rect x="136" y="412" width="58" height="36" rx="4" fill="#aab2ba"/>',
       '<text x="165" y="435" text-anchor="middle" font-size="13" fill="#20252b">USB</text>']
for i, name in enumerate(BOARD_PINS):
    used = name in ("D1", "D2") or i in (5, 6)
    y = FIRST + i * STEP
    out.append(f'<circle cx="84" cy="{y}" r="4.5" fill="#59626b"/>')
    out.append(f'<circle cx="246" cy="{y}" r="4.5" fill="{"#ffd21f" if used else "#59626b"}"/>')
    if y > 160 or used:
        out.append(f'<text x="234" y="{y + 5}" text-anchor="end" font-size="14" '
                   f'fill="{"#fff" if used else "#98a2ac"}">{name}</text>')
# OLED module
out.append('<rect x="560" y="80" width="250" height="250" rx="8" fill="#17418f"/>'
           '<rect x="576" y="142" width="218" height="124" fill="#0a0c0f"/>'
           '<text x="685" y="300" text-anchor="middle" font-size="15" fill="#fff">OLED, 128x64, I2C</text>'
           '<g fill="#fff"><path d="M596 166h9v22h16v-22h9v50h-9v-19h-25zM640 166h34v29h-25v12h25v9h-34v-30h25v-11h-25z"/>'
           '<path d="M596 236h76v12h-76z"/></g><path d="M672 236h100v12H672z" fill="#434b54"/>')
for i, (label, color, target) in enumerate(WIRES):
    x, y = 625 + i * 40, 96
    lane = 28 + i * 13
    turn = 330 + {"D1": 120, "D2": 80, "3V3": 40, "GND": 0}[target]
    end = pin_y(target)
    path = f"M{x} {y}V{lane}H{turn}V{end}H246"
    out.append(f'<path d="{path}" fill="none" stroke="#f4f6f7" stroke-width="11" stroke-linejoin="round"/>')
    out.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="6" stroke-linejoin="round" '
               'stroke-linecap="round"/>')
for i, (label, color, target) in enumerate(WIRES):
    x = 625 + i * 40
    out.append(f'<circle cx="{x}" cy="96" r="5.5" fill="#ffd21f"/>'
               f'<text x="{x}" y="125" text-anchor="middle" font-size="14" fill="#fff">{label}</text>')
    y = 372 + (i // 2) * 34
    lx = 540 + (i % 2) * 160
    out.append(f'<path d="M{lx} {y}h26" stroke="{color}" stroke-width="6" stroke-linecap="round"/>'
               f'<text x="{lx + 38}" y="{y + 6}" font-size="17" fill="#17181b">{label} to {target}</text>')
out.append("</svg>")
(Path(__file__).parent.parent / "site" / "wiring.svg").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
