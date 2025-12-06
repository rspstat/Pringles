# 📍 회로도 위치 기반 시각화 기능 (신규)

**추가 날짜**: 2024년 12월 6일  
**상태**: ✅ 완성  
**기능**: 부품의 실제 위치 좌표를 활용한 회로도 배치 시각화

---

## 🎯 기능 개요

### 기존 시각화의 문제점
- ❌ 추상적인 그래프 형태 (노드와 엣지만 표시)
- ❌ 사용자가 회로도와 연관성을 느끼기 어려움
- ❌ 부품 배치 위치 정보를 활용하지 않음

### 새로운 기능의 장점
- ✅ **실제 회로도 배치** 그대로 표시
- ✅ **부품 타입별 색상** 구분 (저항, 커패시터, IC 등)
- ✅ **부품명과 값** 함께 표시
- ✅ **사용자가 직관적으로 회로 파악** 가능
- ✅ **오류 표시 준비** (향후 오류 부품 강조)

---

## 🛠️ 기술 구현

### 1. 백엔드 수정 (circuit_graph_analyzer.py)

#### 추가된 함수
```python
@staticmethod
def extract_components_with_positions(graph: CircuitGraph) -> List[Dict[str, Any]]:
    """
    부품의 위치 정보와 함께 추출 (위치 기반 시각화용)
    
    Returns:
        [
            {
                "name": "R1",
                "type": "resistor",
                "value": "10k",
                "x": 100,
                "y": 50,
                "package": "0603",
                "reference": "R1"
            },
            ...
        ]
    """
```

#### 분석 결과에 포함
```python
return {
    "success": True,
    "graph_stats": {...},
    "connectivity": {...},
    "...": {...},
    "components_with_positions": [...]  # 🆕 추가됨
}
```

**코드 위치**:
```
backend/app/services/circuit_graph_analyzer.py
  ├─ analyze_circuit_graph() - 함수 수정
  └─ extract_components_with_positions() - 새로운 함수
```

---

### 2. 프론트엔드 수정 (Graphvisualizationmodal.jsx)

#### 새로운 뷰 추가
```jsx
const drawSchematicView = (ctx, width, height) => {
    // 1. 부품 위치 정보 추출
    // 2. 좌표 범위 계산
    // 3. 캔버스에 맞게 스케일링
    // 4. 부품을 타입별 색상으로 그리기
    // 5. 부품명과 값 표시
    // 6. 범례 표시
}
```

#### 탭 버튼 추가
```jsx
<button
    className={`tab-btn ${selectedView === 'schematic' ? 'active' : ''}`}
    onClick={() => setSelectedView('schematic')}
>
    📍 회로도 배치
</button>
```

**코드 위치**:
```
frontend/src/components/Graphvisualizationmodal.jsx
  ├─ selectedView 상태에 'schematic' 추가
  ├─ drawGraph() - 조건 추가
  ├─ drawSchematicView() - 새로운 함수 (100+ 줄)
  └─ 탭 버튼 영역 수정
```

---

## 📊 시각화 세부사항

### 색상 코드
| 색상 | 부품 타입 | HEX |
|------|---------|-----|
| 🟢 초록 | Resistor (저항) | #10b981 |
| 🟠 주황 | Capacitor (커패시터) | #f59e0b |
| 🟣 보라 | Inductor (인덕터) | #8b5cf6 |
| 🔵 파랑 | IC (칩) | #3b82f6 |

### 좌표 변환
```
1. 원본 좌표 범위 계산
   minX, maxX, minY, maxY

2. 캔버스 크기 계산 (여백 제외)
   canvasWidth = width - 120px (양쪽 60px)
   canvasHeight = height - 120px

3. 스케일 계산
   scaleX = canvasWidth / (maxX - minX)
   scaleY = canvasHeight / (maxY - minY)
   scale = min(scaleX, scaleY) // 비율 유지

4. 캔버스 좌표로 변환
   canvasX = offsetX + (origX - minX) * scale
   canvasY = offsetY + (origY - minY) * scale
```

### 표시 요소
```
┌─────────────────────────────────┐
│  📍 회로도 배치 시각화           │
├─────────────────────────────────┤
│                                 │
│   배경 그리드 (선택사항)          │
│   ┌─────────────────────────┐   │
│   │  ⭕ R1 (10k)           │   │
│   │  ⭕ C1 (100uF)         │   │
│   │  ⭕ U1 (ATmega)        │   │
│   └─────────────────────────┘   │
│                                 │
│   범례:                         │
│   🟢 R (저항)                   │
│   🟠 C (커패시터)                │
│   🟣 L (인덕터)                  │
│   🔵 IC (칩)                     │
│                                 │
│   통계: 총 8개 부품              │
└─────────────────────────────────┘
```

---

## 🔄 사용 흐름

### 사용자 관점
```
1. 회로 분석 완료
   ↓
2. "회로 그래프 시각화" 버튼 클릭
   ↓
3. 시각화 모달 오픈
   ├─ 기존 탭:
   │  - 네트워크 그래프
   │  - 연결성 분석
   │  - 중심성 분석
   │
   └─ 🆕 새 탭:
      📍 회로도 배치
      └─ 실제 부품 배치 표시
         (부품명, 값, 위치, 색상)
         
4. 사용자가 부품의 실제 배치 위치 확인
5. 회로 설계 의도 파악 가능
```

---

## 🎨 특징

### 1. 직관적 시각화
- 사용자가 회로도를 보는 것처럼 자연스러운 느낌
- 추상적인 그래프가 아닌 실제 배치도

### 2. 정보 밀도
- 각 부품: 이름, 값, 위치, 색상
- 범례와 통계 정보

### 3. 확장성
- 향후 오류 부품에 빨간 테두리 추가 가능
- 오류 부품 강조 표시 가능
- 마우스 오버 시 상세 정보 표시 가능

### 4. 성능
- Canvas 기반 (빠른 렌더링)
- 그리드 배경 (좌표 이해 용이)

---

## 📝 테스트 케이스

### 테스트 1: 정상 회로
```
파일: root_normal.kicad_sch
기대 결과:
  - 5~10개 부품 배치도 표시
  - 부품 타입별 색상 다양
  - 좌표 변환 정상 작동
```

### 테스트 2: 오류 회로
```
파일: root_broken.kicad_sch
기대 결과:
  - 부품 배치도 표시
  - 나머지 기능 정상 (시각화는 오류와 무관)
  - 좌표 변환 정상
```

### 테스트 3: 계층 구조
```
파일: root.kicad_sch + sub_*.kicad_sch
기대 결과:
  - 병합된 모든 부품 표시
  - 부품 개수 정확 (총 N개 부품)
```

---

## 🚀 향후 개선사항

### Phase 1 (현재)
- ✅ 부품 위치 기반 시각화
- ✅ 부품 타입별 색상
- ✅ 부품명, 값 표시

### Phase 2 (추천)
- ⏳ 오류 부품 강조 (빨간 테두리)
- ⏳ 마우스 오버 상세 정보
- ⏳ 와이어 연결 표시

### Phase 3 (선택)
- ⏳ 오류 부품 클릭 → 오류 상세 보기
- ⏳ 부품 필터링 (타입별)
- ⏳ 줌/팬 기능

---

## 💻 코드 변경 요약

### 백엔드
```
파일: circuit_graph_analyzer.py
  - analyze_circuit_graph() 함수:
    + components_with_positions 추가
    + extract_components_with_positions() 호출
  
  - 새 함수 추가 (50줄):
    + extract_components_with_positions()
    + 부품 이름, 타입, 값, 위치 추출
    + 반환: List[Dict]
```

### 프론트엔드
```
파일: Graphvisualizationmodal.jsx
  - selectedView 상태: 'network' → 'schematic' 추가
  
  - drawGraph() 함수:
    + selectedView === 'schematic' 조건 추가
    + drawSchematicView 호출
  
  - 새 함수 추가 (120줄):
    + drawSchematicView(ctx, width, height)
    + 좌표 변환, 그리드, 부품 그리기, 범례, 통계
  
  - 탭 버튼:
    + 📍 회로도 배치 탭 추가 (첫 번째)
    + 기존 탭 (네트워크, 연결성, 중심성) 유지
```

---

## ✅ 검증 체크리스트

- [x] 백엔드: components_with_positions 추출 함수 작성
- [x] 백엔드: analyze_circuit_graph() 함수 수정
- [x] 프론트엔드: drawSchematicView() 함수 작성
- [x] 프론트엔드: 좌표 변환 로직 구현
- [x] 프론트엔드: 부품 타입별 색상 적용
- [x] 프론트엔드: 부품명, 값 표시
- [x] 프론트엔드: 범례 표시
- [x] 프론트엔드: 통계 정보 표시
- [x] 탭 버튼 추가 (📍 회로도 배치)

---

## 📞 사용 방법

### 1. 회로 분석 후 시각화 버튼 클릭
```
AnalysisDashboard
  → "회로 그래프 시각화" 버튼
  → GraphVisualizationModal 오픈
```

### 2. 탭 선택
```
탭:
- 📍 회로도 배치 (NEW!)  ← 여기 클릭
- 네트워크 그래프
- 연결성 분석
- 중심성 분석
```

### 3. 결과 확인
```
실제 회로 배치에 따른 부품 위치 시각화
  ↓
부품 타입별 색상 구분
  ↓
부품명, 값, 패키지 정보 확인
```

---

**문서 버전**: 1.0  
**최종 수정**: 2024년 12월 6일  
**대상**: 개발팀
