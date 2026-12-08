# 데이터 파이프라인

원본 hwp/pdf 기출자료 → 텍스트 추출 → 쟁점 태깅 → 사례집 결합 → 정제 → 쟁점 레지스트리 → 앱 데이터(`../data/`).

원래 이 스크립트들은 Claude 세션의 임시 폴더(`AppData\Local\Temp\...\scratchpad`)에만 있어서
세션이 끝나면 사라질 위험이 있었다. 2026-07-27에 전부 저장소로 옮기고, 하드코딩된 절대경로를
[`scripts/paths.py`](scripts/paths.py) 상수 참조로 바꿨다.

---

## 폴더 구성

| 경로 | 내용 | 커밋됨 |
|---|---|:-:|
| `scripts/` | 파이프라인 스크립트 57개 + `paths.py` | ○ |
| `source/` | **태깅 결과 = 파이프라인의 정본 입력.** `{과목}_사례_final.json` 5과목 + `공법_변시_final.json` | ○ |
| `casebook/` | 사례집 파싱 블록 3종 + 공법 목차(`toc_raw`/`toc_matched`) | ○ |
| `registry/` | 쟁점 레지스트리 스냅샷 `issues_*.json`, `exam_issues_*.json` | ○ |
| `work/` | 중간 산출물(`final/`, `registry/`). 재생성 가능하므로 커밋 안 함 | ✕ |

`source/`와 `casebook/`만 있으면 `../data/` 전체를 처음부터 다시 만들 수 있다.
**2026-07-27 기준 공법·형사법·민사법 3과목 모두 재생성 결과가 커밋된 데이터와 바이트 단위로 동일함을 확인했다.**

---

## 재생성 방법

```bash
cd pipeline/scripts

# 공법
python -X utf8 merge_casebook_공법.py        # source + casebook → work/final/공법_사례_full.json
python -X utf8 apply_clean.py                # → work/final/공법_사례_full_clean.json
python -X utf8 build_issue_registry.py       # → work/registry/issues_공법.json  (PUB)
python -X utf8 build_case_app_data.py        # → ../../data/공법/

# 형사법
python -X utf8 merge_casebook_형사법.py
python -X utf8 clean_apply_형사법.py
python -X utf8 build_issue_registry_형사법.py   # CRI
python -X utf8 build_case_app_data_형사법.py

# 민사법
python -X utf8 merge_casebook_민사법.py
python -X utf8 clean_apply_민사법.py
python -X utf8 build_issue_registry_민사법.py   # CIV
python -X utf8 build_case_app_data_민사법.py

# 문항 라벨을 원본 시험지 표기로 재부여 — 앱 데이터 생성 뒤 반드시 실행
python -X utf8 extract_exam_plans.py                # hwp → exam_plans.json (세 과목, 십수 분)
for s in 공법 형사법 민사법; do python -X utf8 relabel_from_paper.py $s --write; done

# 쟁점 분야(헌법/행정법, 형법/형사소송법, 민법/상법/민사소송법) 재분류
python -X utf8 reclassify_issues.py --write   # 인자 없으면 세 과목 전부

# 민사법 변시 1·2·3회 채점 근거 보강 (정연석 책에 요약만 있는 회차)
python -X utf8 add_cbt_answers.py --write
python -X utf8 add_commercial_bar_answers.py --write   # 민사 변시 제3문(상법)에 작은 변사기 정리본 답안
python -X utf8 add_commercial_insight_bar_answers.py --write   # 작은 변사기에 없는 설문 16개에 인사이트 상법 해설(pipeline/insight_bar/)
python -X utf8 classify_issues_confirmed.py --write    # reclassify_issues.py 뒤에. 남은 미분류 쟁점을 확정표로

# 사례집 답안의 뒤바뀐 당사자 기호(乙→江·己, 丙→內·因, 戊→成 …) 되돌리기
python -X utf8 fix_casebook_party.py --write

# 국제법·국제거래법 — 사례집이 없어 두 단계로 끝난다
python -X utf8 build_subject_simple.py 국제법 INT
python -X utf8 build_subject_simple.py 국제거래법 ITL
```

문항 라벨은 이제 **원본 시험지가 정본이다.** 배점 누적으로 문 경계를 찾던
`relabel_groups.py`의 100점 규칙은 민사법에 성립하지 않았고(제15회는 150/100/100),
공법·형사법도 시험지 표기와 어긋난 라벨이 많았다(`사례1-`·`설문1..11`은 시험지에 없는
표기다). 지금은 세 과목 165건 모두 시험지에서 읽어 확정하고 `groupSource`가 전부
`"시험지"`다. `relabel_groups.py`는 시험지가 없는 새 과목용으로만 남겨 둔다.

`extract_exam_plans.py`는 개인 자료 폴더의 hwp를 읽으므로 그 폴더가 없으면 건너뛴다.
결과인 `pipeline/casebook/exam_plans.json`은 저장소에 있으니, hwp 없이도
`relabel_from_paper.py`만으로 재빌드된다. 인자만 주면 미리보기, `--write`를 붙여야 쓴다.

**배점을 검산하는 기준은 만점이다** — 공법·형사법 200점, 민사법 350점. 시험지는
「1. …답하시오. (45점)」 아래 「① …(10점) ② …(5점)」처럼 문항 총배점을 같이 적는 일이
잦아, 그대로 더하면 두 번 세게 된다. 총합이 만점을 넘으면 소계로 보이는 배점을 걷어내
맞추되, 답이 여럿이면 그 시험은 보류한다.

`-X utf8`은 필수다. 윈도우 콘솔 기본 인코딩(cp949)으로는 한글 파일명·출력이 깨진다.

`build_case_app_data_*.py`는 `../data/{과목}/`을 **덮어쓴다.** 실행 후 `git diff`로 의도한 변경만
들어갔는지 확인할 것. 아무 변경이 없으면 재생성이 정확히 재현된 것이다.

### 새 과목 추가할 때

**사례집이 없으면** `build_subject_simple.py {과목} {접두사}` 하나로 끝난다. 태깅 결과
(`source/{과목}_사례_final.json`)만 있으면 정제·레지스트리·앱 데이터를 한 번에 만든다.
국제법(INT)·국제거래법(ITL)이 이 길로 들어왔다.

**사례집이 있으면** `형사법` 접미사가 붙은 4개 스크립트를 복사해 과목명·접두사·사례집
파싱 규칙을 바꾼다. 사례집은 책마다 마커 형식이 달라서 `split_casebook_*.py`는 매번 새로
써야 한다(→ [책별 마커 형식](#책별-사례집-마커-형식)).

---

## 단계별 스크립트

### 0. 원본 추출 (로컬 hwp/pdf 필요 — `CASE_RAW` 환경변수)
| 스크립트 | 역할 |
|---|---|
| `extract_zips.py`, `rebuild_zip.py` | zip 자료 해제/재압축 (`zip` CLI가 없어 파이썬 `zipfile` 사용) |
| `extract_text.py`, `extract_text_all.py` | hwp → txt (`pyhwp`의 `hwp5txt`. 한글 COM 자동화는 쓰지 않음) |
| `probe_casebooks.py`, `test_pdf_extract.py` | 사례집 PDF에 텍스트층이 있는지 사전 판별 |
| `pdf2txt.py` | 텍스트층 있는 PDF → txt |
| `organize_txt.py`, `split_type.py`, `redistribute_giwok.py` | 과목/시험유형별 폴더 재배치 |
| `check_dupes.py`, `diff_dupes.py` | 중복 파일 해시 비교 / 내용 차이 확인 |

### 1. 인덱싱·태깅 입력
| 스크립트 | 역할 |
|---|---|
| `index_case_problems.py` | 문제 txt ↔ 채점기준표 txt 짝 맞추기 |
| `prep_tagging_input.py`, `prep_all_tag_inputs.py`, `prep_real_exam.py` | LLM 쟁점 태깅용 경량 입력 파일 생성 |
| `extract_citations.py` | 판례 사건번호·법조문 정규식 추출 (LLM 없이 결정론적) |

### 2. 태깅 결과 병합 → `source/`
| 스크립트 | 역할 |
|---|---|
| `classify.py`, `classify_batch2.py` | 태깅 배치 실행 |
| `merge_tags.py`, `merge_all_subjects.py`, `build_all_subjects.py` | 태깅 결과 + 정규식 추출 + 원문 병합, 무결성 검증 |
| `build_mock_exam_data.py`, `build_real_exam_data.py` | 모의고사/변시 분리 구축 |

### 3. 사례집 결합
| 스크립트 | 역할 |
|---|---|
| `probe_casebook_markers.py`, `probe_criminal_markers.py`, `probe_block_structure.py` | 책마다 다른 사례 구분 마커 형식 조사 |
| `split_casebook.py` / `_criminal.py` / `_civil.py` | 사례집을 사례 블록으로 분할 + 출처 시험에 매핑 → `casebook/*.json` |
| `merge_casebook_{공법,형사법,민사법}.py` | 태깅 데이터에 사례집 모범답안 결합 |

### 4. 정제
| 스크립트 | 역할 |
|---|---|
| `clean_text.py` | **정제기 본체.** `clean_hwp()`(표/그림 placeholder 제거, 빈 줄 축약), `clean_pdf()`(문장 중간 줄바꿈 병합, 페이지 머리글 제거, 조문 표기 정규화, OCR 교정) |
| `apply_clean.py`, `clean_apply_형사법.py`, `clean_apply_민사법.py` | 과목별 적용 + 책별 반복 머리글 제거 규칙 |
| `diagnose_text.py` | 정제 전후 품질 진단 |

> **의도적으로 하지 않는 정제 하나** — 조사(은/는/이/가) 앞 공백 병합은 넣었다가 뺐다.
> "있는 이 사건"의 "이"가 관형사인 경우와 기계적으로 구분이 불가능해서 원문이 훼손된다.

### 5. 쟁점 레지스트리
`build_issue_registry{,_형사법,_민사법}.py` → `work/registry/issues_{과목}.json`

과목 접두사(`PUB`/`CRI`/`CIV`, 예정 `INT`/`ITL`) + 4자리 번호의 **불변 ID**.
기본서 개정으로 목차가 바뀌어도 ID가 무효화되지 않도록 목차 위치를 ID에 넣지 않았다.
표기 흔들림은 `aliases`로 통합하고, 계층은 별도 `path` 필드에 둔다.

### 6. 앱 데이터
`build_case_app_data{,_형사법,_민사법}.py` → `../data/{과목}/index.json` + `exams/*.json` + `../data/issues_{과목}.json`
→ 이어서 `relabel_groups.py`로 문항 라벨 재부여.

### 7. 공법 전용 — 사례집 목차 브라우저
`parse_toc.py` → `match_toc.py` → `build_data_file.py` → `../data/공법/casebook_toc.json`

강성민 헌법·행정법 책의 "편 > 사례" 목차 284건을 파싱해 시험/문항에 94% 매칭.
형사법·민사법은 사례집 구조가 달라 이 모드가 없다(아래 참고).

### 그 밖에
`analyze_trends.py`(출제경향 분석 → [`../docs/경향분석_공법.md`](../docs/경향분석_공법.md)),
`gap_analysis.py`(자료 공백 점검),
`fix_mcq_paths.py`·`remove_bg_video.py`(MCQ 저장소 보수용, 이 앱과 무관),
`build_webapp_data.py`(구버전 웹앱 데이터 생성기, 현재 미사용).

---

## 책별 사례집 마커 형식

사례집은 출판사·저자마다 사례 구분 방식이 전혀 다르고 OCR 오인식도 섞여 있어,
공용 파서를 만들지 못하고 책마다 정규식을 새로 썼다.

| 과목 | 책 | 마커 형식 | 결과 |
|---|---|---|---|
| 공법 | 강성민 헌법 사례형 연습 / 행정법 사례형 연습 | `사례N.` 또는 `사례N` (주제별 편 구성) | 목차 284건, 94% 매칭 |
| 형사법 | 조균석 형사법 사례형 해설 | `사례N. [YY-변시(회)-Q]` (시험 회차순) | 변시 6~15회 10건 |
| 민사법 | 정연석 로스쿨 민사 사례형 기출문제집[해설편] | 책 자체가 `제N문의M` 표기 사용, 회차 머리글 `2026년제15회 변시` / `2025년06모` | 변시 8건 + 모의 25건 |

**자주 만난 OCR 오인식**: 회↔히, 모↔S, 제↔ス, 숫자 누락/중복, 페이지 번호가 머리글에 섞여 들어옴.
민사법 모의고사 머리글의 월 표기(`06`/`08`/`10모`)는 법전협 모의고사가 매년 6·8·10월 시행되는
관례에 따라 각각 1·2·3차로 매핑했다 — **실제 PDF로 검증하지는 못했다.**

---

## 저장소 밖 자료

원본 hwp/pdf와 사례집 txt는 **저작권 자료라 커밋하지 않는다.**
0~1단계 스크립트를 돌리려면 로컬에 원본이 있어야 하고, 경로를 환경변수로 지정해야 한다.

```bash
set CASE_RAW=D:\변시자료\모의고사 기출문제, 모범답안
set CASE_PDF_ROOT=D:\변시자료
set CASE_WORK=D:\tmp\case_work          # 기본값: pipeline/work
set HWP5TXT=C:\Python312\Scripts\hwp5txt.exe
```

2단계 이후(`source/`부터 앱 데이터까지)는 원본 없이 저장소만으로 돌아간다.

기본값은 원 작업 PC(`C:\Users\82109\Desktop\2026\변시대비 자료 및 pdf\...`) 기준이다.
[`scripts/paths.py`](scripts/paths.py) 참고.

---

## 알려진 한계

- **쟁점 자동분류 실패율**: 2026-08-11 `reclassify_issues.py`로 상당 부분 줄였다 — 공법 205→128(48%→30%), 형사법 227→156(41%→28%), 민사법 상법 27→48개. 사례집 목차와 **전용** 사례집 본문을 근거로 쓴다. 통합서를 코퍼스에 넣으면 안 된다 — 기판력·처분권주의가 "민법"으로 뒤집힌다. 남은 미분류는 사례집에도 없는 쟁점이라 근거가 없어 그대로 뒀다.
- **채점근거 공백**: 2026-08-11 기준 없다. 형사법 변시 1~5회는 "조균석 책이 QR 온라인 제공으로 바뀌어 못 쓴다"고 적혀 있었으나 재OCR분에 이미 회차당 47k~100k자가 들어와 있었다. 민사법 변시 1·2·3회(정연석 요약 2~3천 자뿐)는 `add_cbt_answers.py`로 박승수 CBT실전답안을 붙여 1.5만~1.6만 자가 됐다. **세 과목 기출 165건 모두 채점 근거가 있다.** 다만 문항 단위로는 민사법 변시 제3문(상법)이 비어 있었다 — 2026-12-07 `add_commercial_bar_answers.py`로 2~15회를 채웠고(회차에 따라 45~100점분), 1회 제3문과 일부 설문이 남았다가 2026-12-08 `add_commercial_insight_bar_answers.py`로 이정엽 『인사이트 상법 사례형 해설편』 15개 사례를 붙여 빈 설문 16개(350점)를 모두 채웠다.
- **사례집 답안의 당사자 기호**: OCR이 `乙`을 `江`·`己`·`心`, `丙`을 `內`·`因`, `戊`를 `成`, 그리고 `乙`을 `Z`·`ZL`로 흘려 놓는다. 형사법 변시 15회 해설은 `乙`과 `丙`이 **한 번도 안 나올** 만큼 심했다. `fix_casebook_party.py`로 578자를 되돌렸다 — 같은 시험의 **문제 지문**을 근거로 삼아, 지문에 없는 기호만 고친다. 숫자 `6`도 `乙`로 자주 읽히지만 일부러 두었다(조사 `도`를 허용하면 판례번호 `2006도2556`이 걸린다).
- **문항 라벨**: 2026-08-11 세 과목 165건 모두 원본 시험지에서 표제를 읽어 확정했다. `relabel_groups.py`의 100점 규칙은 더 이상 쓰지 않는다.

- **선택과목 지문 공백 5건**: 국제법 2014년 3차, 국제거래법 2013년 1·2차·2016년 1·3차는 지문이 없다. 원본이 과목별로 분리되지 않은 "선택과목 사례형" 통합 파일에만 있기 때문이다. 설문·채점기준표는 있어서 앱에는 넣되 목록과 풀이 화면에 「지문 없음」으로 표시한다.

전체 이슈 목록은 [`../HANDOFF.md`](../HANDOFF.md)의 "미해결 이슈" 참고.

---

## 박승수 「민법 기본사례」 답안 다시 세우기 — `parkbook/`

286사례의 사례집 모범답안(`민사법_박승수_NNN_사례.json`)은 `build_parkss_민사법.py` 가 아니라
쪽 그림 대조 도구 `parkbook/parkbook.py` 가 만든 것이다. 2026-12-08 까지 PC 작업 폴더
(`C:\Users\82109\_civil\tools`)에만 있던 것을 손 교정 표와 함께 저장소로 옮겼다.

```bash
cd pipeline/parkbook
python -X utf8 parkbook.py all --check    # 세운 답안 = 사이트 데이터인지(다르면 종료 코드 1)
python -X utf8 parkbook.py all --write    # 답안·casebook_cases.json 갈아 끼움
python -X utf8 parkbook.py 183            # 사례 하나를 화면에
```

| 파일 | 내용 |
|---|---|
| `keep/park_pre.json` | **엮어 둔 글** — 쪽을 읽어 엮은 답안(손 교정 전). 재빌드의 출발점 |
| `park_fix.py` · `park_bodyfix.py` · `park_memofix.py` · `park_tabfix.py` | 쪽 그림 대조 손 교정 표(「지금 글 → 바른 글」) |
| `park_sealfix.py` | 2026-12-07 에 자리를 잃은 교정 79건(`RETIRED`)과, 확정 본문에 맞추는 줄 교정 48사례 131묶음(`SEAL`). `park_seal.py` 가 만든다 |
| `keep/park_sym_51.json` · `keep/park_tags_v1.json` | 쪽 뼈대(사례 첫 쪽) · 제목 옆 작은 글씨 자리 |

**쪽을 다시 읽지 않는다.** 쪽 읽기는 낱말을 고를 때 그때의 사이트 데이터(낱말집·아는 판례번호)에
기대므로 읽을 때마다 글이 조금 달라지고, 그러면 「지금 글 → 바른 글」 짝인 손 교정이 자리를 잃는다.
2026-12-07 에 전체를 다시 읽어 엮어 둔 글이 덮였고, 그 상태로 `all --write` 를 하면 49사례가 옛 오독으로
돌아갔다(경고 79건). 지금은 엮어 둔 글을 저장소에 묶어 두고 기본으로 거기서 세운다(옛 `--post`).
`--reread`(스캔·OCR 이 있는 PC 에서만)는 다시 읽은 글을 `work/parkbook/park_reread.json` 에만 남기고
사이트 데이터는 쓰지 않는다.

본문을 고칠 때는 `park_bodyfix.py`(본문 `BODY`·문제 글 `PROB`) 따위 손 교정 표에 적고
`all --write` → `all --check` 로 경고 0건·다른 사례 0개를 확인한다. 새 교정이 `SEAL` 의 줄과 겹치면
「맞춤 교정 자리가 0곳」 경고가 난다 — 그때는 `park_sealfix.SEAL` 의 바른 줄(둘째 칸)을 고친다.
고친 뒤에는 `slice_basis.js --write` 도 돌린다.
