"""Revise slide 4 only, preserving every other package entry byte for byte."""
from pathlib import Path
from datetime import datetime
from copy import deepcopy
from io import BytesIO
from hashlib import sha256
from zipfile import ZipFile, ZIP_DEFLATED
import json
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN
from build_first4 import box, text

HERE = Path(__file__).resolve().parent
TARGET = HERE.parent / '20261214_labseminar_takamoto.pptx'


def replace(shape, value, size=None):
    tf = shape.text_frame
    paragraph = tf.paragraphs[0]
    props = deepcopy(paragraph.runs[0]._r.rPr) if paragraph.runs else None
    pp = deepcopy(paragraph._p.pPr)
    tf.clear()
    for i, line in enumerate(value.split('\n')):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        if pp is not None:
            if p._p.pPr is not None:
                p._p.remove(p._p.pPr)
            p._p.insert(0, deepcopy(pp))
        r = p.add_run()
        r.text = line
        if props is not None:
            r._r.insert(0, deepcopy(props))
        if size:
            r.font.size = Pt(size)


def main():
    original = TARGET.read_bytes()
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup = HERE / f'before_slide4_revision_{stamp}.pptx'
    backup.write_bytes(original)
    prs = Presentation(BytesIO(original))
    slide = prs.slides[3]
    shapes = list(slide.shapes)
    assert shapes[7].text == '手作業モデル'
    assert shapes[20].text == '対向面：internal_zy_c1'
    assert shapes[34].text == '隣接面：stt_px'

    replace(shapes[3], '基本モデルを出発点に、内部パネル・機器の追加とSTT配置の変更を検証する。')
    replace(shapes[7], '基本モデル')
    replace(shapes[20], '内部構造・機器追加モデル')
    replace(shapes[34], 'STT隣接面配置モデル')
    replace(shapes[15], 'STT：上面 ／ LCT：下面')
    replace(shapes[29], 'STT：上面 ／ LCT：下面')
    replace(shapes[42], 'STT：側面 ／ LCT：下面')

    for idx in (5, 18, 32):
        shapes[idx].height = Inches(9.3)
    for idx in (16, 30, 43):
        shapes[idx].top = Inches(12.43)
    replace(shapes[17], '内部機器：電源制御器・推進系', size=21)
    replace(shapes[44], '内部機器：電源制御器・推進系', size=21)
    replace(shapes[31], '共通の2機器 ＋ 追加5機器\n電池・計算機・送信機・ホイール・ジャイロ', size=18)
    shapes[31].top = Inches(13.02)
    shapes[31].height = Inches(.83)

    # Common two internal units in all three schematic buses.
    # Positions/sizes are deliberately schematic, as stated on the slide.
    for x in (2.42, 10.77, 19.12):
        for dx, y, label in ((.30, 7.95, '電源'), (2.0, 9.18, '推進')):
            unit = box(slide, x+dx, y, 1.15, .56, 'F7EAD2', 'B58B45')
            unit.name = f'共通内部機器：{label}'
            text(slide, label, x+dx+.03, y+.055, 1.09, .44,
                 size=18, color='7C5B27', bold=True, align=PP_ALIGN.CENTER)

    # Three purple additional units already exist in the user's drawing;
    # add two more to represent the five extra units in the richer model.
    for x, y in ((11.2, 7.35), (12.35, 7.35)):
        sh = box(slide, x, y, .54, .44, 'E7DDF1', '9C86B0')
        sh.name = '追加内部機器（模式図）'

    slide.notes_slide.notes_text_frame.text = (
        '模式図：外板の一部を省略し、機器位置・寸法を簡略化している。\n'
        '青：STT、橙：LCT、緑：内部パネル・リブ、黄：共通内部機器、紫：追加内部機器。\n'
        '基本モデルにも、STT隣接面配置モデルにも、電源制御器PCDUと推進系PROPがある。内部パネルなしは内部機器なしを意味しない。\n'
        '内部構造・機器追加モデルには、同じPCDU・PROPに加えてBAT、OBC、TX、RW、GYROの5機器を置いている。\n'
        '内部パネルとリブも追加している。追加機器の熱ソリッドと構造の板は区別する。\n'
        '対応：基本モデル＝手作業モデル、内部構造・機器追加モデル＝internal_zy_c1、STT隣接面配置モデル＝stt_px。リポジトリ名は発表画面には表示しない。\n'
        '対向面と隣接面では配置と内部構造がともに異なるため、配置の効果だけを切り出した比較ではない。構成ごとに係数を再同定する。\n'
        '出典：inputs/spacecraft_models/stt_px.yaml、internal_zy_c1.yaml、元スライドのモデル説明。'
    )
    buf = BytesIO()
    prs.save(buf)
    replacements = {str(slide.part.partname).lstrip('/'),
                    str(slide.notes_slide.part.partname).lstrip('/')}
    buf.seek(0)
    result = BytesIO()
    with ZipFile(BytesIO(original)) as source, ZipFile(buf) as generated:
        with ZipFile(result, 'w', ZIP_DEFLATED) as out:
            for entry in source.infolist():
                out.writestr(entry, generated.read(entry.filename) if entry.filename in replacements
                             else source.read(entry.filename))
    candidate = HERE / 'slide4_revision_candidate.pptx'
    candidate.write_bytes(result.getvalue())
    with ZipFile(BytesIO(original)) as before, ZipFile(candidate) as after:
        changed = {name for name in before.namelist() if before.read(name) != after.read(name)}
        assert changed == replacements, changed
    check = Presentation(candidate)
    visible = '\n'.join(s.text for s in check.slides[3].shapes if s.has_text_frame)
    assert not any(word in visible for word in ('手作業モデル', 'internal_', 'stt_px'))
    assert visible.count('内部機器：電源制御器・推進系') == 2
    assert '追加5機器' in visible
    assert len(check.slides) == len(prs.slides)
    for el in list(check.slides._sldIdLst)[4:]:
        check.slides._sldIdLst.remove(el)
        check.part.drop_rel(el.rId)
    check.save(HERE / 'first4_preview.pptx')
    (HERE / 'slide4_revision_manifest.json').write_text(json.dumps({
        'source_sha256': sha256(original).hexdigest(),
        'candidate': str(candidate), 'backup': str(backup),
        'changed_entries': sorted(changed)
    }, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Candidate saved:', candidate)
    print('Changed package entries:', sorted(changed))
    print('All other slides and package entries preserved byte for byte.')


if __name__ == '__main__':
    main()
