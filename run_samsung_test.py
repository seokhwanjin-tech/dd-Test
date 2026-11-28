"""삼성닷컴_테스트.ipynb 를 처음부터 끝까지 실행한다. (bat 파일에서 호출)

    python run_samsung_test.py        테스트 : 상품 2개  -> 삼성닷컴_테스트.csv  (노트북에 출력 저장)
    python run_samsung_test.py all    전체   : 페이지 전체 -> 삼성닷컴_전체.csv
                                               (원본 노트북은 그대로 두고, 실행 결과는
                                                삼성닷컴_전체수집.ipynb 로 따로 저장)
"""
import os
import re
import sys
import time
import asyncio

import nbformat
import pandas as pd
from nbconvert.preprocessors import ExecutePreprocessor, CellExecutionError

if sys.platform == "win32":                       # Windows 에서 jupyter 커널 경고 방지
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

HERE = os.path.dirname(os.path.abspath(__file__))
NB   = os.path.join(HERE, "삼성닷컴_테스트.ipynb")
FULL = len(sys.argv) > 1 and sys.argv[1].lower() == "all"

if FULL:
    CSV_NAME, NB_OUT, LABEL = "삼성닷컴_전체.csv", os.path.join(HERE, "삼성닷컴_전체수집.ipynb"), "전체"
else:
    CSV_NAME, NB_OUT, LABEL = "삼성닷컴_테스트.csv", NB, "테스트(상품 2개)"
CSV = os.path.join(HERE, CSV_NAME)

print("=" * 60)
print(f" 삼성닷컴 냉장고 수집 실행 - {LABEL}")
print("=" * 60)
print("노트북 :", NB)
print("Chrome 창이 열리고 자동으로 수집합니다. 창을 닫지 마세요.")
if FULL:
    print("전체 수집은 옵션 조합이 많아 수 분 걸립니다.")
print()

nb = nbformat.read(NB, as_version=4)
if FULL:                                          # 설정 셀의 두 값만 바꿔서 실행
    first = next(c for c in nb.cells if c.cell_type == "code")
    src = re.sub(r"(?m)^N_PRODUCTS\s*=.*$", "N_PRODUCTS = None                   # 전체 수집", first.source)
    src = re.sub(r"(?m)^OUT_CSV\s*=.*$", f'OUT_CSV    = "{CSV_NAME}"', src)
    if src == first.source:
        sys.exit("설정 셀에서 N_PRODUCTS / OUT_CSV 를 찾지 못했습니다.")
    first.source = src

ep = ExecutePreprocessor(timeout=3600, kernel_name="python3")

t0 = time.time()
ok = True
try:
    ep.preprocess(nb, {"metadata": {"path": HERE}})
except CellExecutionError as e:
    ok = False
    print("\n[실패] 노트북 실행 중 오류가 발생했습니다.")
    print(str(e)[-2000:])
finally:
    nbformat.write(nb, NB_OUT)                     # 실패해도 어디까지 실행됐는지 남긴다

print(f"\n소요 시간 : {time.time() - t0:.0f}초")
if ok and os.path.exists(CSV):
    df = pd.read_csv(CSV, dtype={"가격": "Int64"})
    print(f"[완료] {CSV_NAME} 저장 - {len(df)}행 (상품 {df['카드순번'].nunique()}개)\n")
    if FULL:
        print(df["가격표기방식"].value_counts().to_string(), "\n")
        print("실행 결과 노트북 :", os.path.basename(NB_OUT))
    else:
        with pd.option_context("display.width", 200, "display.max_columns", None):
            print(df[["모델명", "옵션", "가격", "가격표기방식", "용량"]].to_string(index=False))

sys.exit(0 if ok else 1)
