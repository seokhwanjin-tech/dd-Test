"""삼성닷컴 Product_Monitoring.ipynb 를 처음부터 끝까지 실행한다. (모니터링 실행기에서 호출)

노트북 셀을 순서대로 실행하고 실행 결과(출력)를 노트북에 저장한 뒤,
노트북이 만든 보고서를 화면에 출력한다.
"""
import os
import sys
import time
import asyncio
import datetime

import nbformat
from nbconvert.preprocessors import ExecutePreprocessor, CellExecutionError

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

HERE   = os.path.dirname(os.path.abspath(__file__))
NB     = os.path.join(HERE, "삼성닷컴 Product_Monitoring.ipynb")
REPORT = os.path.join(HERE, f"삼성닷컴Monitoring_report_{datetime.datetime.now():%Y_%m_%d}.txt")

print("=" * 60)
print(" 삼성닷컴 신규/단종 모니터링 - 주방가전 > 냉장고")
print("=" * 60)
print("Chrome 창이 열리고 자동으로 상품 리스트를 수집합니다. 창을 닫지 마세요.\n")

os.environ["MONITOR_AUTORUN"] = "1"           # 노트북의 버튼 셀이 클릭 없이 바로 실행하도록
nb = nbformat.read(NB, as_version=4)
ep = ExecutePreprocessor(timeout=1800, kernel_name="python3")

t0 = time.time()
ok = True
try:
    ep.preprocess(nb, {"metadata": {"path": HERE}})
except CellExecutionError as e:
    ok = False
    print("[실패] 노트북 실행 중 오류가 발생했습니다.")
    print(str(e)[-2000:])
finally:
    nbformat.write(nb, NB)

print(f"소요 시간 : {time.time() - t0:.0f}초\n")
if ok and os.path.exists(REPORT):
    with open(REPORT, encoding="utf-8") as f:
        print(f.read())
    print("[완료] 모니터링이 끝났습니다.")

sys.exit(0 if ok else 1)
