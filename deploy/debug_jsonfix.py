import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from skill.video.glm import _try_fix_json, parse_json_content

NL = chr(10)
snippet = '{"a": "xx' + NL + 'yy"' + NL + '"b": 2}'
print("snippet repr:", repr(snippet))
print("_try_fix_json:", _try_fix_json(snippet))
print("parse_json_content:", parse_json_content("结果 " + snippet + " 完"))
