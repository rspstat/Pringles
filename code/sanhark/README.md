# 🔧 회로 자동 분석 시스템 (Circuit Auto-Analyzer)

**KiCad 회로도의 전기적 오류와 구조적 결함을 자동으로 감지하는 웹 기반 ERC(Electrical Rule Check) 시스템**

---

## 📋 프로젝트 개요

### 핵심 기능
- ✅ **전원 단락 감지** (Power Short Detection) - 좌표 기반 와이어 추적
- ✅ **출력 충돌 감지** (Output Conflict Detection) - 신호 충돌 자동 탐지
- ✅ **구조적 오류 검증** (Structural Error Check) - IPC-7351 표준 기반
- ✅ **설계 품질 등급** (Design Quality Grading) - S~D 등급 자동 산정
- ✅ **자재 명세서 생성** (BOM Generation) - 자동 부품 리스트 작성
- ✅ **계층 구조 지원** (Hierarchical Sheet Support) - 다중 시트 자동 병합

---

## 🛠️ 기술 스택

### Backend
- **Framework**: FastAPI (Python)
- **Database**: Supabase (PostgreSQL)
- **KiCad 파서**: S-Expression 기반 커스텀 파서
- **검증 엔진**: 좌표 기반 토폴로지 분석

### Frontend
- **Framework**: React + Vite
- **UI Library**: Lucide Icons, React Markdown
- **차트**: Custom SVG visualizations

---

## 📊 지원 파일 형식 및 버전

### ✅ 지원하는 버전
- **KiCad 6.0 이상** (S-Expression 포맷)
  - KiCad 6.0, 6.1 (LTS)
  - KiCad 7.0, 7.1
  - KiCad 8.0 (최신)

### 파일 형식
- **회로도**: `.kicad_sch` (S-Expression 기반)
- **PCB**: `.kicad_pcb` (S-Expression 기반)

### ⚠️ 미지원 형식 (Scope 외)
- KiCad 5.x 이전 (`.sch` 텍스트 포맷)
- Eagle, Altium 등 타사 형식

---

## 🚀 설치 및 실행

### 사전 요구사항
```bash
Python 3.9+
Node.js 16+
Supabase 계정
```

### Backend 설정
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# .env 파일 생성
SUPABASE_URL=your_url
SUPABASE_KEY=your_key
GOOGLE_API_KEY=your_gemini_key

python app/main.py
```

### Frontend 설정
```bash
cd frontend
npm install
npm run dev
```

---

## 🔍 핵심 검증 알고리즘

### 1. 전원 단락 감지
```
1. 모든 와이어의 좌표 추출
2. VCC/GND 심볼 위치 파악
3. 와이어 시작점/끝점과 심볼 거리 계산
4. 거리 < 15픽셀 → CRITICAL 오류
```

**결과**: 🔥 "전원 단락 (Wire Short)"

### 2. 출력 충돌 감지
```
1. 로직 IC(74HC, ATmega 등) 식별
2. 각 와이어의 연결된 IC 개수 계산
3. 2개 이상의 로직 IC가 같은 와이어에 연결 → CRITICAL 오류
```

**결과**: ⚡ "출력 충돌 (Output Conflict)"

### 3. 등급 산정
```
전기적 무결성 (40% 가중치)
├─ CRITICAL 오류 감지 → 0점
├─ ERROR 오류 → 점수 감소
└─ WARNING → 경미한 감점

최종 등급:
├─ S: 90점 이상 (Excellent)
├─ A: 80~89점 (Good)
├─ B: 70~79점 (Fair)
├─ C: 60~69점 (Needs Improvement)
└─ D: 0~59점 (Poor)

CRITICAL 오류 있을 때 → D 등급 강제
```

---

## 📈 분석 결과 예시

### ✅ 정상 회로 (S 등급)
```
📊 5 개의 부품 구성
🚨 0 개의 논리적 오류
⚠️ 0 개의 구조적 오류

설계 품질 평가: 94.2점 (S 등급)
```

### ⚠️ 오류 회로 (D 등급)
```
📊 5 개의 부품 구성
🚨 2 개의 논리적 오류
  - 🔥 전원 단락
  - ⚡ 출력 충돌
⚠️ 2 개의 구조적 오류
  - 부품 값 미지정
  - 풋프린트 미지정

설계 품질 평가: 56.8점 (D 등급)
전기적 무결성: 0점 (CRITICAL 오류로 인한 페널티)
```

---

## 🧪 테스트 시나리오

### 1단계: 정상 파일 테스트
```bash
업로드: normal_circuit.kicad_sch
예상 결과: S~A 등급, 오류 0~2개
```

### 2단계: 오류 파일 테스트
```bash
업로드: error_circuit.kicad_sch (전원 단락 + 출력 충돌)
예상 결과: D 등급, 논리적 오류 2개, 전기적 무결성 0점
```

### 3단계: 실제 오픈소스 회로도 테스트
- GitHub에서 KiCad 프로젝트 다운로드
- 호환성 및 안정성 검증

---

## 🎓 시스템 강점

1. **자동화**: 설계자가 명시적으로 ERC를 실행하지 않아도 업로드 시 자동 검증
2. **정확성**: 좌표 기반 토폴로지 분석으로 실제 와이어 연결성 파악
3. **사용자 친화적**: 시각적 등급 표시 및 구체적인 수정 제안
4. **확장성**: 새로운 검증 규칙 추가 용이한 모듈식 구조

---

## ⚠️ 알려진 제한사항

1. **KiCad 5.x 미지원**: 레거시 `.sch` 포맷은 지원하지 않음
2. **타사 형식 미지원**: Eagle, Altium 등 호환 안 됨
3. **고급 신호 무결성 분석**: High-speed 신호 integrity는 미제공
4. **3D PCB 검증**: 3D footprint 충돌 감지는 미지원

---

## 📝 라이센스

MIT License

---

## 👨‍💻 개발 정보

- **개발 기간**: 2024년 11월 ~ 12월
- **졸업 작품**: 대학교 졸업 작품
- **심사자**: [교수님 이름]

---

## 🚀 향후 개선 사항

- [ ] KiCad 8.0+ 신기능 지원 확대
- [ ] 고급 신호 무결성 분석 (SI)
- [ ] 3D PCB 검증
- [ ] 실시간 협업 분석
- [ ] 분석 결과 히스토리 저장

---

**"버전 명시": 본 시스템은 KiCad 6.0 이상의 S-Expression 포맷을 기반으로 설계되었습니다.**
