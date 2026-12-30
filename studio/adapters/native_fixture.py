"""Create a synthetic 1000 x 1000 mm DXF fixture for GstarCAD 2020 interface testing."""
from pathlib import Path
import sys, shutil, json
def main():
    if len(sys.argv)!=2:
        print('Usage: native_fixture.py NEW_OUTPUT_DIRECTORY'); return 2
    out=Path(sys.argv[1]).resolve()
    if out.exists():
        print('Output directory already exists; choose a new name to avoid overwriting files.'); return 1
    try:
        import ezdxf
    except ImportError:
        print('ezdxf is missing. Run studio.ps1 prepare only when you authorize installing it into the project environment.'); return 1
    out.mkdir(parents=True)
    doc=ezdxf.new('R2010')
    doc.header['$INSUNITS']=4
    doc.layers.new('AI-STUDIO-TEST', dxfattribs={'color':3})
    model=doc.modelspace()
    model.add_lwpolyline([(0,0),(1000,0),(1000,1000),(0,1000)],close=True,dxfattribs={'layer':'AI-STUDIO-TEST'})
    model.add_text('AI STUDIO DXF SMOKE TEST - 1000 mm',dxfattribs={'height':35,'insert':(0,-100)})
    path=out/'layout-test.dxf'
    doc.saveas(path)
    loaded=ezdxf.readfile(path)
    polylines=list(loaded.modelspace().query('LWPOLYLINE'))
    assert loaded.header['$INSUNITS']==4 and len(polylines)==1 and polylines[0].closed
    assert [tuple(x[:2]) for x in polylines[0].get_points('xy')]==[(0,0),(1000,0),(1000,1000),(0,1000)]
    for name in ('gstarcad-smoke.lsp','sketchup-smoke.rb'):
        shutil.copy2(Path(__file__).resolve().parent/name,out/name)
    (out/'fixture-check.json').write_text(json.dumps({'purpose':'Synthetic compatibility fixture only, not project geometry','dxf_version':loaded.dxfversion,'units':'mm','expected_shape_mm':[1000,1000],'layer':'AI-STUDIO-TEST','readback':'pass','native_cad_open_save':'not tested','native_skp_save':'not tested'},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Fixture written and DXF readback passed:', path)
    print('Open separately in GstarCAD 2020 and measure the test rectangle. Real DWG/SKP save requires local application verification.')
    return 0
if __name__=='__main__':raise SystemExit(main())
