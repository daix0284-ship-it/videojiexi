import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from skill.video.glm import parse_json_content

# 组合瑕疵：字符串内裸换行 + 键之间缺逗号
bad = '结果 {"a": "xx\nyy"\n"b": 2} 完'
print(parse_json_content(bad))
print(parse_json_content('{"ok": 1}'))
print(parse_json_content('```json\n{"fenced": true}\n```'))
