"""PDFページ数・テキスト抽出・全頁描画。リポジトリルートから実行する。"""
from pathlib import Path
import json
import fitz
from PIL import Image, ImageDraw

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[2]


def render_pdf(path, tag, selected=None):
    out = BASE / 'verification'
    doc = fitz.open(path)
    pages = list(range(len(doc))) if selected is None else selected
    extraction = []
    geometry = []
    for index in pages:
        page = doc[index]
        extraction.append(f'PAGE {index + 1}\n{page.get_text()}')
        pix = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5))
        pix.save(out / f'{tag}_page_{index + 1:02}.png')
        for block in page.get_text('dict')['blocks']:
            for line in block.get('lines', []):
                for span in line['spans']:
                    x0, y0, x1, y1 = span['bbox']
                    if x0 < 0 or y0 < 0 or x1 > page.rect.width or y1 > page.rect.height:
                        geometry.append({'page': index + 1, 'bbox': span['bbox'], 'text': span['text']})
    for offset in range(0, len(pages), 4):
        sheet = Image.new('RGB', (1800, 2550), 'white')
        draw = ImageDraw.Draw(sheet)
        for cell, index in enumerate(pages[offset:offset + 4]):
            im = Image.open(out / f'{tag}_page_{index + 1:02}.png')
            im.thumbnail((890, 1235))
            x, y = (cell % 2) * 900, (cell // 2) * 1275
            draw.text((x + 10, y + 5), f'{tag} PDF p.{index + 1}', fill='black')
            sheet.paste(im, (x, y + 25))
        sheet.save(out / f'{tag}_review_{offset // 4 + 1:02}.png')
    (out / f'{tag}_text.txt').write_text('\n'.join(extraction), encoding='utf-8')
    result = {'path': str(path), 'total_pages': len(doc), 'rendered_pages': [p + 1 for p in pages],
              'out_of_page_text': geometry}
    (out / f'{tag}_geometry.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    doc.close()
    return result


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--tag', default='main')
    parser.add_argument('--sources', action='store_true')
    args = parser.parse_args()
    if args.sources:
        sources = [
            ('cui', 'On_Orbit_Caliblation_techniques.pdf', None),
            ('swarm', 'SWARM_STT.pdf', None),
            ('hu', 'On-Board_Thermal_Motion_Compensation_Method_for_Pointing_Errors_of_the_Remote_Sensor_Aboard_a_Three-Axis_Stabilized_Geostationary_Satellite.pdf', None),
            ('janus', 'JANUS_Optical_Head_Line_of_Sight_Temperature_dependence_Characterization_and_Validation_by_on_ground_test.pdf', None),
            ('tbird', 'On-orbit results of pointing, acquisition, and tracking for the.pdf', [0, 1]),
        ]
        result = [render_pdf(ROOT / 'docs' / 'literature' / name, tag, pages)
                  for tag, name, pages in sources]
    else:
        result = render_pdf(BASE / 'main.pdf', args.tag)
    print(json.dumps(result, ensure_ascii=False, indent=2))
