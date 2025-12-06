# 🔍 회로 오류 검증 시스템 완전 가이드

팀원들이 쉽게 이해할 수 있도록 정리한 검증 로직 설명서

---

## 📌 목차
1. [검증 시스템 개요](#검증-시스템-개요)
2. [검증 종류별 상세 설명](#검증-종류별-상세-설명)
3. [코드 위치](#코드-위치)
4. [오류 심각도 단계](#오류-심각도-단계)
5. [검증 흐름도](#검증-흐름도)

---

## 🎯 검증 시스템 개요

### 검증 3가지 분류

| 분류 | 이름 | 심각도 | 감지 방법 |
|------|------|--------|---------|
| 논리적 | 전원 단락 | CRITICAL | 좌표 기반 와이어 추적 |
| 논리적 | 출력 충돌 | CRITICAL | 좌표 기반 IC 연결성 분석 |
| 구조적 | 값 미지정 | WARNING | 부품 속성 검사 |
| 구조적 | 풋프린트 미지정 | WARNING | 부품 정보 검증 |

---

## 🔧 검증 종류별 상세 설명

### 1️⃣ 전원 단락 (Power Short) - CRITICAL ⚠️

#### 개념
```
VCC와 GND가 와이어로 직접 연결되어 있는 상태
→ 회로 파손, 화재 위험
```

#### 감지 방법
```
1단계: 모든 와이어의 좌표 추출
   예: Wire 1: (50, 50) → (50, 70)

2단계: VCC/GND 심볼 위치 파악
   VCC 위치: (50, 50)
   GND 위치: (50, 70)

3단계: 와이어 끝점과 심볼 거리 계산
   거리 = √((x1-x2)² + (y1-y2)²)
   
4단계: 거리 < 15픽셀 → 연결된 것으로 판정
   거리 = 0 → VCC 직접 연결 ❌
   거리 = 20 → 근처 하지만 비연결 ✓
```

#### 코드 흐름
```python
# backend/app/services/circuit_validator.py
def _detect_wire_short_by_coordinates(parts, wires, labels):
    """
    1. VCC/GND 심볼 찾기
    2. 각 와이어의 끝점과 거리 계산
    3. 거리 < 15픽셀 → CRITICAL 오류
    """
    # 와이어의 모든 포인트 순회
    for wire in wires:
        points = wire.get("points", [])
        # VCC와 GND가 모두 이 와이어에 연결되었나?
        if vcc_connected and gnd_connected:
            return {
                "severity": "critical",
                "title": "🔥 전원 단락 (Wire Short)",
                "message": "VCC와 GND가 와이어로 직접 연결"
            }
```

#### 감지 예시
```
✅ 감지됨 (오류)
  Wire: (50, 50) → (50, 70)
  VCC: (50, 50) ← 거리 0
  GND: (50, 70) ← 거리 0
  결과: CRITICAL 오류

❌ 감지 안 됨 (정상)
  Wire: (50, 50) → (50, 70)
  VCC: (50, 50) ← 거리 0
  GND: (100, 100) ← 거리 70
  결과: 오류 없음
```

---

### 2️⃣ 출력 충돌 (Output Conflict) - CRITICAL ⚠️

#### 개념
```
두 개 이상의 출력 핀이 같은 와이어에 연결됨
→ 신호 충돌, 부품 손상
예: ATmega328P의 TX와 FT232의 TX가 같은 선에 연결
```

#### 감지 방법
```
1단계: 로직 IC 식별 (74HC*, ATmega, FT232 등)
   U1: ATmega328P at (100, 50) ← 로직 IC
   U2: FT232 at (150, 50) ← 로직 IC

2단계: 각 와이어의 연결된 IC 개수 계산
   Wire 1: (60, 50) → (60, 80)
   ├─ U1 거리: 10픽셀 ← 연결됨
   └─ U2 거리: 20픽셀 ← 연결됨
   결과: 2개 IC가 같은 와이어에 연결

3단계: 2개 이상 → CRITICAL 오류
```

#### 코드 흐름
```python
# backend/app/services/circuit_validator.py
def _detect_output_conflict_by_coordinates(parts, wires):
    """
    1. 로직 IC 목록 생성
    2. 각 와이어별로 연결된 IC 개수 세기
    3. 2개 이상 → CRITICAL 오류
    """
    logic_ics = [
        {'name': 'U1', 'x': 100, 'y': 50},
        {'name': 'U2', 'x': 150, 'y': 50}
    ]
    
    for wire in wires:
        connected_ics = []
        for ic in logic_ics:
            if distance(wire, ic) < 15:  # 거리 < 15픽셀
                connected_ics.append(ic)
        
        if len(connected_ics) >= 2:
            return {
                "severity": "critical",
                "title": "⚡ 출력 충돌",
                "message": f"{connected_ics[0]} 와 {connected_ics[1]} 출력 충돌"
            }
```

#### 감지 예시
```
✅ 감지됨 (오류)
  Wire: (60, 50) → (60, 80)
  U1 (출력): (100, 50) ← 거리 40, 연결됨
  U2 (출력): (150, 50) ← 거리 90, 거리 계산
  IC 개수: 2개 → CRITICAL

❌ 감지 안 됨 (정상)
  Wire: (60, 50) → (60, 80)
  U1 (출력): (100, 50) ← 거리 40, 연결됨
  U2 (입력): (150, 50) ← 입력이므로 고려 안 함
  IC 개수: 1개 → 문제 없음
```

---

### 3️⃣ 값 미지정 (Missing Value) - WARNING ⚠️

#### 개념
```
저항, 커패시터 등의 값이 지정되지 않은 상태
예: R_EMPTY (값 없음) → BOM 생성 불가
```

#### 감지 방법
```
1단계: 각 부품 순회
   R_BAD: Reference
   100k: Value ✓
   
   R_EMPTY: Reference
   (없음): Value ❌

2단계: 부품 타입이 저항/커패시터/인덕터인가?
   저항/커패시터/인덕터 → 값이 필수

3단계: 값이 비어있으면 WARNING 오류
```

#### 코드 흐름
```python
# backend/app/services/circuit_validator.py
def _check_component_selection(data):
    """
    1. 모든 부품 순회
    2. 타입 확인 (저항, 커패시터, 인덕터)
    3. 값이 비어있으면 WARNING 추가
    """
    for part in parts:
        if part['type'] in ['resistor', 'capacitor', 'inductor']:
            if not part.get('value'):  # 값이 없으면
                issues.append({
                    "severity": "warning",
                    "title": "부품 값 미지정",
                    "message": f"{part['name']}: 값이 지정되지 않음"
                })
```

#### 감지 예시
```
✅ 감지됨 (경고)
  부품: R_EMPTY
  타입: resistor ← 값이 필수
  값: (없음) ❌
  결과: WARNING

❌ 감지 안 됨 (정상)
  부품: R1
  타입: resistor ← 값이 필수
  값: 10k ✓
  결과: OK
```

---

### 4️⃣ 풋프린트 미지정 (Missing Footprint) - WARNING ⚠️

#### 개념
```
부품의 PCB 풋프린트(실제 배치 정보)가 지정되지 않은 상태
→ PCB 레이아웃 불가능
```

#### 감지 방법
```
1단계: 부품별로 footprint 정보 확인
   C1: Package_0805 ✓
   C_NO_FOOT: (없음) ❌

2단계: 전원 심볼, 가상 부품 제외
   #PWR01 → 스킵 (전원 심볼)
   #FLAG → 스킵 (가상 부품)

3단계: 실제 부품인데 footprint 없으면 WARNING
```

#### 코드 흐름
```python
# backend/app/services/circuit_validator.py
def _check_footprint(data):
    """
    1. 모든 부품 순회
    2. 전원 심볼/가상 부품 제외
    3. footprint가 비어있으면 WARNING
    """
    for part in parts:
        # 전원 심볼, 가상 부품 제외
        if part['type'] in ['power', 'gnd', 'power_symbol']:
            continue
        if part['name'].startswith('#'):
            continue
        
        # 실제 부품이면 footprint 필수
        if not part.get('footprint'):
            issues.append({
                "severity": "warning",
                "title": "풋프린트 미지정",
                "message": f"{part['name']}: IPC-7351 표준 풋프린트 필요"
            })
```

#### 감지 예시
```
✅ 감지됨 (경고)
  부품: C_NO_FOOT
  타입: capacitor ← 실제 부품
  Footprint: (없음) ❌
  결과: WARNING

❌ 감지 안 됨 (무시)
  부품: #PWR01
  타입: power_symbol ← 전원 심볼
  Footprint: (없음)
  결과: 무시 (전원 심볼은 PCB에 없음)
```

---

## 🗂️ 코드 위치

### 검증 엔진 코드

```
backend/
├── app/
│   ├── services/
│   │   ├── circuit_validator.py      ← 핵심 검증 로직
│   │   │   ├── validate()            ← 메인 검증 함수
│   │   │   ├── _basic_logical_check()      ← 논리적 오류 검사
│   │   │   │   ├── _detect_wire_short_by_coordinates()    ← 전원 단락 감지
│   │   │   │   └── _detect_output_conflict_by_coordinates() ← 출력 충돌 감지
│   │   │   ├── _check_component_selection() ← 값 미지정 검사
│   │   │   └── _check_footprint()         ← 풋프린트 미지정 검사
│   │   │
│   │   ├── kicad_parser.py           ← KiCad 파일 파싱
│   │   ├── circuit_service.py        ← 회로 분석 조율
│   │   └── design_quality_scorer.py  ← 등급 계산
```

### 각 함수 상세 설명

#### 1. `validate(parsed_data, file_path)` - 메인 검증 함수
- **위치**: `circuit_validator.py:50`
- **역할**: 모든 검증 수행
- **입력**: KiCad 파서 결과, 파일 경로
- **출력**: 논리적/구조적 오류 목록

#### 2. `_basic_logical_check(data)` - 논리적 오류 검사
- **위치**: `circuit_validator.py:292`
- **역할**: 전원 단락, 출력 충돌, 연결성 검사
- **핵심 로직**:
  ```python
  # 전원 단락 감지
  vcc_gnd_short = _detect_wire_short_by_coordinates(parts, wires, labels)
  
  # 출력 충돌 감지
  output_conflict = _detect_output_conflict_by_coordinates(parts, wires)
  ```

#### 3. `_detect_wire_short_by_coordinates()` - 전원 단락
- **위치**: `circuit_validator.py:746`
- **수정 히스토리**:
  - v1: 단순 부품 좌표만 확인
  - v2: 와이어의 점(points) 구조 지원 추가
  - v3: 거리 임계값 15픽셀로 조정 ✅ (최종)

#### 4. `_detect_output_conflict_by_coordinates()` - 출력 충돌
- **위치**: `circuit_validator.py:826`
- **수정 히스토리**:
  - v1: position 객체에서 좌표 추출 추가
  - v2: 와이어 points 구조 지원
  - v3: 74HC*, ATmega, FT232 등 로직 IC 식별 강화 ✅ (최종)

#### 5. `_check_component_selection()` - 값 미지정
- **위치**: `circuit_validator.py:510`
- **체크 대상**: resistor, capacitor, inductor
- **심각도**: WARNING

#### 6. `_check_footprint()` - 풋프린트 미지정
- **위치**: `circuit_validator.py:597`
- **체크 대상**: 전원 심볼/가상 부품 제외한 모든 부품
- **심각도**: WARNING

---

## 📊 오류 심각도 단계

### CRITICAL (치명적)
```
발견 시:
- 전기적 무결성 점수: 0점 (페널티)
- 최종 등급: D 등급 강제
- 최종 점수: 56.9점 이하

포함되는 오류:
1. 전원 단락 (Power Short)
2. 출력 충돌 (Output Conflict)
```

**영향**: 시스템이 작동하지 않음 → 즉시 수정 필요

### ERROR (오류)
```
발견 시:
- 감점 처리
- 등급 영향

포함되는 오류:
(현재 없음 - 향후 추가 가능)
```

### WARNING (경고)
```
발견 시:
- 경미한 감점
- BOM 생성 시 정보 누락 위험

포함되는 오류:
1. 값 미지정 (Missing Value)
2. 풋프린트 미지정 (Missing Footprint)
```

**영향**: 설계는 되지만 제조 단계에서 문제 가능

### INFO (정보)
```
발견 시:
- 점수 영향 없음
- 참고 정보만 제공

포함되는 오류:
(현재 없음)
```

---

## 🔄 검증 흐름도

### 전체 흐름
```
파일 업로드
    ↓
[KiCad 파일 파싱]
├─ 부품 목록 추출
├─ 와이어 정보 추출
├─ 전원 심볼 위치 파악
└─ 로직 IC 식별
    ↓
[검증 시작]
├─ 📍 좌표 기반 검증
│  ├─ 전원 단락? → CRITICAL
│  └─ 출력 충돌? → CRITICAL
├─ 📋 속성 기반 검증
│  ├─ 값 미지정? → WARNING
│  └─ 풋프린트 미지정? → WARNING
└─ 📊 구조 기반 검증
    ↓
[오류 분류 및 카운팅]
├─ logical_errors (논리적)
└─ structural_errors (구조적)
    ↓
[등급 산정]
├─ CRITICAL 있음? → D 등급 (0점)
├─ ERROR 있음? → 감점
└─ WARNING 있음? → 경미한 감점
    ↓
[최종 리포트 생성]
├─ 🚨 오류 요약
├─ 💡 수정 제안
├─ 📋 BOM 생성
└─ 📊 등급 표시
```

### 전원 단락 감지 상세 흐름
```
와이어 순회
    ↓
Wire.points 추출
    ↓
각 Point마다:
├─ VCC 위치와 거리 계산
│  └─ < 15px? → VCC 연결 ✓
├─ GND 위치와 거리 계산
│  └─ < 15px? → GND 연결 ✓
    ↓
VCC와 GND 모두 연결됨?
├─ YES → CRITICAL ❌
└─ NO → OK ✓
```

### 출력 충돌 감지 상세 흐름
```
로직 IC 목록 생성
├─ "74HC" 포함?
├─ "U_LOGIC" 포함?
└─ type == "ic"?
    ↓
와이어 순회
    ↓
각 와이어마다:
├─ 로직 IC 거리 계산
│  ├─ 첫 번째 IC: < 15px? → 연결 ✓
│  ├─ 두 번째 IC: < 15px? → 연결 ✓
│  └─ ...
    ↓
같은 와이어에 2개 이상 IC 연결?
├─ YES → CRITICAL ❌
└─ NO → OK ✓
```

---

## 💡 주요 설정값

### 거리 임계값
```python
DISTANCE_THRESHOLD = 15  # 픽셀

의미:
- 부품 좌표와 와이어 포인트 거리
- < 15px → 연결된 것으로 판정
- >= 15px → 연결되지 않은 것으로 판정
```

### 부품 타입 필터링
```python
STRUCTURAL_CHECK_TYPES = ['resistor', 'capacitor', 'inductor']
IGNORE_TYPES = ['power', 'gnd', 'power_symbol']
IGNORE_PREFIX = '#'

의미:
- resistor/capacitor/inductor만 값 필수
- power_symbol, gnd는 스킵
- #로 시작하는 부품(#PWR01 등) 무시
```

### 로직 IC 식별 패턴
```python
LOGIC_IC_PATTERNS = [
    '74HC*',     # TTL 로직 IC
    '74HCT*',    # TTL 로직 IC
    'U_LOGIC',   # 커스텀 패턴
    'ATmega*',   # 마이크로컨트롤러
    'FT232',     # USB 시리얼
]

의미:
- 위 패턴 중 하나 포함 → 로직 IC로 인식
- 로직 IC 출력 핀이 여러 개 연결되면 출력 충돌
```

---

## ✅ 테스트 케이스

### 테스트 1: 전원 단락 감지
```
파일: root_broken.kicad_sch
오류:
  ✅ 🔥 전원 단락 (Wire Short)
     Wire: (50, 50) → (50, 70)
     VCC와 GND 직접 연결

결과: CRITICAL, D 등급
```

### 테스트 2: 출력 충돌 감지
```
파일: sub_logic.kicad_sch
오류:
  ✅ ⚡ 출력 충돌 (Output Conflict)
     U_LOGIC1과 U_LOGIC2의 출력 핀 충돌

결과: CRITICAL, D 등급
```

### 테스트 3: 값 미지정
```
파일: final_test.kicad_sch
오류:
  ✅ 부품 값 미지정
     R_EMPTY: resistor 값 없음

결과: WARNING, 감점
```

### 테스트 4: 풋프린트 미지정
```
파일: final_test.kicad_sch
오류:
  ✅ 풋프린트 미지정
     C_NO_FOOT: Package 없음

결과: WARNING, 감점
```

---

## 🔧 개발자 가이드

### 새로운 검증 규칙 추가 방법

#### 1단계: 검증 함수 작성
```python
# circuit_validator.py
@staticmethod
def _check_new_rule(data: Dict) -> List[Dict]:
    """새로운 검증 규칙"""
    issues = []
    
    # 검증 로직...
    
    issues.append({
        "type": "new_rule",
        "category": "structural",  # or "logical"
        "severity": "warning",      # or "error", "critical"
        "title": "제목",
        "message": "메시지",
        "suggestion": "수정 방법"
    })
    
    return issues
```

#### 2단계: validate()에 통합
```python
# validate() 함수에 추가
structural_errors["new_rule"] = CircuitValidator._check_new_rule(parsed_data)
```

#### 3단계: 테스트
```python
# 테스트 파일로 검증
result = validate(parsed_data, file_path)
print(result["validation"]["structural_errors"]["new_rule"])
```

---

## 📞 FAQ

### Q1: 거리 임계값 15픽셀은 어떻게 정해졌나?
**A**: 실제 테스트 데이터셋 기반으로 조정됨
- 너무 작으면(< 5px): 오차 범위 내 오류 감지 불가
- 너무 크면(> 30px): 근처에 있는 부품도 연결 판정
- 15px: 최적 균형점 ✅

### Q2: 새로운 IC 타입 추가하려면?
**A**: `_detect_output_conflict_by_coordinates()`의 로직 IC 패턴 수정
```python
# 현재:
if ("74HC" in part_name or "U_LOGIC" in part_name or ...):

# 새로운 IC 추가:
if ("74HC" in part_name or "STM32" in part_name or ...):
```

### Q3: CRITICAL 오류 시 왜 무조건 0점?
**A**: 전원 단락과 출력 충돌은 회로 자체가 작동 불가능한 상태
- 다른 설계 품질은 의미 없음
- 안전성 우선 정책: "뻗은 회로는 등급 없음"

---

## 📚 참고 자료

- KiCad 공식 문서: https://kicad.org/
- S-Expression 포맷: https://en.wikipedia.org/wiki/S-expression
- IPC-7351 표준: PCB 풋프린트 표준
- ERC (Electrical Rule Check): 일반적인 회로 검증 기법

---

**작성일**: 2024년 12월
**버전**: 1.0 (최종)
**대상**: 팀원 온보딩 문서
