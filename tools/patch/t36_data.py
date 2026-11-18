from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
data = root / 'alicat_console' / 'data'
data.mkdir(parents=True, exist_ok=True)

catalogue = [
    'Air', 'Ar', 'CH4', 'CO2', 'CO', 'C2H6', 'C2H4', 'C3H8', 'C4H10',
    'C2H2', 'He', 'H2', 'Kr', 'N2', 'N2O', 'Ne', 'NH3', 'NO', 'NO2', 'O2',
    'SO2', 'Xe', 'H2S', 'Cl2', 'HCl', 'SF6', 'C3H6', 'C4H8', 'C5H12',
    'C6H14', 'C7H16', 'C8H18', 'D2', 'Kr-84',
]
payload = {
    'source': 'vendored Alicat standard-gas names',
    'verified_against_flowvision': False,
    'note': ('Replace with the export of AlicatStandardGases.json from the '
             'FlowVision install once the rig is back online.'),
    'gases': catalogue,
}
import json
(data / 'alicat_gases.json').write_text(
    json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print('vendored', len(catalogue), 'gas names')