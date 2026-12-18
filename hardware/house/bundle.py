from pathlib import Path
import ast, json, subprocess
here=Path(__file__).resolve().parent
modules=here.parents[1]/'build/room-web/node_modules'
panels=ast.literal_eval((here/'model.py').read_text().split('panels = ')[1].split('hinge =')[0].strip())
src='const WALLS='+json.dumps(sum(panels.values(),[]))+';\n'+(here/'viewer.js').read_text(encoding='utf-8-sig')
js=subprocess.run([str(modules/'@esbuild/win32-x64/esbuild.exe'),'--bundle','--minify','--legal-comments=none'],input=src.encode(),cwd=modules.parent,stdout=subprocess.PIPE,check=True).stdout.decode()
license=(modules/'three/LICENSE').read_text()
(here/'Preview.html').write_text((here/'viewer.template.html').read_text(encoding='utf-8-sig').replace('APP_SCRIPT','/*'+license+'*/\n'+js),encoding='utf-8')
