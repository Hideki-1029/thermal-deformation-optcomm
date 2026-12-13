from pptx import Presentation
from pathlib import Path
from zipfile import ZipFile
from lxml import etree as E
m=Path('../20261214_labseminar_takamoto.pptx')
b=Path('before_story.pptx');f=Path('story.pptx')
a=Presentation(b);p=Presentation(f)
assert len(a.slides)==len(p.slides)==35 and ZipFile(f).testzip()==None
for i,l in enumerate(p.slides,1):
 if i not in range(13,18):
  assert E.tostring(l._element)==E.tostring(a.slides[i-1]._element)
 else:
  assert any(s.has_text_frame and s.text==str(i)+' / 23' for s in l.shapes)
  print(i,[(r.get('sz')) for r in l._element.xpath('.//a:rPr') if int(r.get('sz',2800))<2800 and not r.xpath('./a:solidFill/a:srgbClr[@val="666F79"]')])
assert b.read_bytes()==m.read_bytes()
m.write_bytes(f.read_bytes())
assert m.read_bytes()==f.read_bytes()
print('verified')
