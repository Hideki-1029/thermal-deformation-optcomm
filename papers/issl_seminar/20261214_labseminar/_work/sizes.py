from pptx import Presentation
from collections import Counter
from lxml import etree as E
p=Presentation('before_font28.pptx')
for i,l in enumerate(list(p.slides)[:23],1):
 print(i,end=' ')
 for s in l.shapes:
  if s.has_chart:
   print('chart',Counter(s.chart._chartSpace.xpath('.//a:defRPr/@sz')),end=' ')
  if not s.has_text_frame:continue
  for a in s._element.xpath('.//a:r'):
   t=''.join(a.xpath('./a:t/text()'))
   if not t.strip():continue
   sz=int((a.xpath('./a:rPr/@sz') or ['0'])[0])/100
   if sz>=28:continue
   c=(a.xpath('./a:rPr/a:solidFill/*/@val') or ['?'])[0]
   if c in ['666F79','808080','7F7F7F']:continue
   print(f'{s.shape_id}:{t[:5]}({sz:g},{c})',end=' ');break
 print()
