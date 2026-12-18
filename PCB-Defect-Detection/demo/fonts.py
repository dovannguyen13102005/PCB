"""Make local render-only Inter instances from the SIL OFL webfont subsets."""
import sys
from pathlib import Path

WORK = Path(__file__).resolve().parent / 'work'
sys.path.insert(0,str(WORK / 'deps'))
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.merge import Merger

def make_fonts():
    for weight in (450,550,650,720):
        dest = WORK / f'inter{weight}.ttf'
        if dest.exists():
            continue
        sources = []
        for sub in ('latin','vietnamese'):
            font = TTFont(WORK.parent.parent / 'assets' / 'fonts' / f'inter-{sub}.woff2')
            instantiateVariableFont(font,{'wght':weight},inplace=True)
            font.flavor=None
            subset=WORK / f'{sub}{weight}.ttf'
            # Avoid cross-subset ligature definitions on the combining fonts.
            for table in ('GDEF','GSUB','GPOS','STAT'):
                if table in font: del font[table]
            font.save(subset)
            sources.append(str(subset))
        out = Merger().merge(sources)
        out.save(dest)

if __name__ == '__main__':
    make_fonts()
