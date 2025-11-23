"""
회로 설계 품질 점수 산출 시스템
Circuit Design Quality Score Calculator
"""
from typing import Dict, Any, List
import math


class DesignQualityScorer:
    """회로 설계 품질 평가 및 점수 산출"""
    
    # 카테고리별 가중치 (합 = 1.0)
    WEIGHTS = {
        "electrical_integrity": 0.40,   # 전기적 무결성 (가장 중요)
        "component_selection": 0.20,    # 부품 선택
        "design_complexity": 0.15,      # 설계 복잡도
        "manufacturability": 0.15,      # 제조 용이성
        "maintainability": 0.10         # 유지보수성
    }
    
    # 등급 기준
    GRADE_THRESHOLDS = {
        'S': 90,  # Excellent
        'A': 80,  # Good
        'B': 70,  # Fair
        'C': 60,  # Needs Improvement
        'D': 0    # Poor
    }
    
    @staticmethod
    def calculate_quality_score(analysis_result: Dict[str, Any]) -> Dict[str, Any]:
        """
        회로 분석 결과로부터 품질 점수 계산
        
        Args:
            analysis_result: analyze_circuit_file()의 결과
        
        Returns:
            {
                "total_score": float,
                "grade": str,
                "categories": {...},
                "recommendations": [...]
            }
        """
        if not analysis_result.get("success"):
            return {
                "success": False,
                "error": "분석 결과가 유효하지 않습니다"
            }
        
        validation = analysis_result.get("validation", {})
        parsed_data = analysis_result.get("parsed_data", {})
        bom = analysis_result.get("bom", {})
        stats = parsed_data.get("statistics", {})
        
        # 각 카테고리 점수 계산
        categories = {
            "electrical_integrity": DesignQualityScorer._score_electrical_integrity(
                validation, stats
            ),
            "component_selection": DesignQualityScorer._score_component_selection(
                parsed_data, validation, bom
            ),
            "design_complexity": DesignQualityScorer._score_design_complexity(
                stats, parsed_data
            ),
            "manufacturability": DesignQualityScorer._score_manufacturability(
                parsed_data, bom
            ),
            "maintainability": DesignQualityScorer._score_maintainability(
                parsed_data, validation
            )
        }
        
        # 가중 평균으로 총점 계산
        total_score = sum(
            categories[cat]["score"] * DesignQualityScorer.WEIGHTS[cat]
            for cat in categories
        )
        
        # 등급 부여
        grade = DesignQualityScorer._get_grade(total_score)
        
        # 개선 권장사항 수집
        recommendations = DesignQualityScorer._generate_recommendations(categories)
        
        return {
            "success": True,
            "total_score": round(total_score, 1),
            "grade": grade,
            "categories": categories,
            "recommendations": recommendations,
            "summary": DesignQualityScorer._generate_summary(total_score, grade, categories)
        }
    
    @staticmethod
    def _score_electrical_integrity(validation: Dict, stats: Dict) -> Dict[str, Any]:
        """전기적 무결성 점수 (40%)"""
        score = 100.0
        issues = []
        
        error_count = validation.get("summary", {}).get("error_count", 0)
        warning_count = validation.get("summary", {}).get("warning_count", 0)
        
        # 오류/경고 감점
        score -= error_count * 10  # 오류 1개당 -10점
        score -= warning_count * 3  # 경고 1개당 -3점
        
        if error_count > 0:
            issues.append(f"심각한 전기적 오류 {error_count}개 발견")
        if warning_count > 0:
            issues.append(f"전기적 경고 {warning_count}개 발견")
        
        # 전원 네트 확인
        power_symbols = stats.get("power_symbols", 0)
        if power_symbols == 0:
            score -= 10
            issues.append("전원 심볼이 없습니다")
        
        # 정규화 (0~100)
        score = max(0, min(100, score))
        
        return {
            "score": round(score, 1),
            "max_score": 100,
            "issues": issues,
            "status": "good" if score >= 80 else "warning" if score >= 60 else "poor"
        }
    
    @staticmethod
    def _score_component_selection(parsed_data: Dict, validation: Dict, bom: Dict) -> Dict[str, Any]:
        """부품 선택 점수 (20%)"""
        score = 100.0
        issues = []
        
        parts = parsed_data.get("parts", [])
        real_parts = [p for p in parts if p.get("type") != "power_symbol"]
        
        # 부품 값 미지정 체크
        missing_values = sum(1 for p in real_parts if not p.get("value"))
        score -= missing_values * 3
        if missing_values > 0:
            issues.append(f"{missing_values}개 부품의 값이 지정되지 않음")
        
        # 0Ω 저항 사용
        zero_resistors = sum(1 for p in real_parts 
                            if p.get("type") == "resistor" and p.get("value") in ["0", "0R", "0Ω"])
        if zero_resistors > 0:
            score -= zero_resistors * 2
            issues.append(f"0Ω 저항 {zero_resistors}개 사용 (의도 확인 필요)")
        
        # 디커플링 캐패시터 비율
        stats = parsed_data.get("statistics", {})
        component_types = stats.get("component_types", {})
        ic_count = component_types.get("ic", 0)
        cap_count = component_types.get("capacitor", 0)
        
        if ic_count > 0:
            cap_ratio = cap_count / ic_count
            if cap_ratio < 1.0:
                score -= (1.0 - cap_ratio) * 10
                issues.append(f"디커플링 캐패시터 부족 (IC {ic_count}개, 캐패시터 {cap_count}개)")
            elif cap_ratio >= 1.0:
                score += 5  # 보너스
        
        # LED와 전류 제한 저항
        led_count = component_types.get("led", 0)
        resistor_count = component_types.get("resistor", 0)
        if led_count > 0 and resistor_count < led_count:
            score -= 5
            issues.append(f"LED 전류 제한 저항 부족")
        
        score = max(0, min(100, score))
        
        return {
            "score": round(score, 1),
            "max_score": 100,
            "issues": issues,
            "status": "good" if score >= 80 else "warning" if score >= 60 else "poor"
        }
    
    @staticmethod
    def _score_design_complexity(stats: Dict, parsed_data: Dict) -> Dict[str, Any]:
        """설계 복잡도 점수 (15%)"""
        score = 100.0
        issues = []
        
        total_parts = stats.get("total_parts", 0)
        total_sheets = stats.get("total_sheets", 0)
        
        # 부품 수에 따른 복잡도 평가
        if total_parts < 5:
            score -= 10
            issues.append("부품 수가 너무 적음 (5개 미만)")
        elif 10 <= total_parts <= 50:
            score += 10  # 적절한 복잡도 - 보너스
        elif 50 < total_parts <= 100:
            score -= 5
            issues.append("부품 수가 많음 (모듈화 고려)")
        elif total_parts > 100:
            score -= 15
            issues.append("부품 수가 매우 많음 (복잡도 높음)")
        
        # 계층 구조 평가
        if total_sheets > 1:
            score += 10  # 시트 분리 - 보너스
        elif total_parts > 50 and total_sheets == 1:
            score -= 10
            issues.append("부품이 많은데 단일 시트로 구성됨")
        
        # 부품 타입 다양성
        component_types = stats.get("component_types", {})
        type_count = len(component_types)
        
        if type_count < 3 and total_parts > 10:
            score -= 5
            issues.append("부품 타입 다양성 부족")
        
        score = max(0, min(100, score))
        
        return {
            "score": round(score, 1),
            "max_score": 100,
            "issues": issues,
            "metrics": {
                "total_parts": total_parts,
                "total_sheets": total_sheets,
                "component_type_count": type_count
            },
            "status": "good" if score >= 80 else "warning" if score >= 60 else "poor"
        }
    
    @staticmethod
    def _score_manufacturability(parsed_data: Dict, bom: Dict) -> Dict[str, Any]:
        """제조 용이성 점수 (15%)"""
        score = 100.0
        issues = []
        
        stats = parsed_data.get("statistics", {})
        component_types = stats.get("component_types", {})
        
        # BOM 항목 다양성 (적을수록 제조 용이)
        if bom:
            unique_parts = bom.get("total_unique", 0)
            total_quantity = bom.get("total_quantity", 0)
            
            if total_quantity > 0:
                diversity_ratio = unique_parts / total_quantity
                
                if diversity_ratio < 0.3:
                    score += 10  # 부품 종류 적음 - 보너스
                elif diversity_ratio > 0.7:
                    score -= 10
                    issues.append("부품 종류가 너무 다양함 (재고 관리 어려움)")
        
        # 파일 타입별 제조성
        file_type = parsed_data.get("file_type")
        if file_type == "pcb":
            # PCB 관련 제조성 평가
            total_vias = stats.get("total_vias", 0)
            
            if total_vias > 200:
                score -= 10
                issues.append(f"Via 개수 과다 ({total_vias}개)")
            
            avg_trace_length = stats.get("average_trace_length_mm", 0)
            if avg_trace_length > 50:
                score -= 5
                issues.append(f"평균 트레이스 길이가 김 ({avg_trace_length}mm)")
        
        # 커넥터 존재 여부
        connector_count = component_types.get("connector", 0)
        if connector_count == 0 and stats.get("total_parts", 0) > 10:
            score -= 5
            issues.append("외부 연결용 커넥터 없음")
        
        score = max(0, min(100, score))
        
        return {
            "score": round(score, 1),
            "max_score": 100,
            "issues": issues,
            "status": "good" if score >= 80 else "warning" if score >= 60 else "poor"
        }
    
    @staticmethod
    def _score_maintainability(parsed_data: Dict, validation: Dict) -> Dict[str, Any]:
        """유지보수성 점수 (10%)"""
        score = 100.0
        issues = []
        
        stats = parsed_data.get("statistics", {})
        
        # 테스트 포인트 존재 여부
        component_types = stats.get("component_types", {})
        test_points = component_types.get("test_point", 0)
        
        total_parts = stats.get("total_parts", 0)
        if total_parts > 20 and test_points == 0:
            score -= 15
            issues.append("테스트 포인트 없음 (디버깅 어려움)")
        elif test_points > 0:
            score += 10  # 보너스
        
        # 라벨 사용 여부
        total_labels = stats.get("total_labels", 0)
        if total_labels > 5:
            score += 10  # 명확한 네트명 사용 - 보너스
        
        # 시트 구조
        total_sheets = stats.get("total_sheets", 0)
        if total_sheets > 1:
            score += 5  # 모듈화 - 보너스
        
        score = max(0, min(100, score))
        
        return {
            "score": round(score, 1),
            "max_score": 100,
            "issues": issues,
            "metrics": {
                "test_points": test_points,
                "labels": total_labels
            },
            "status": "good" if score >= 80 else "warning" if score >= 60 else "poor"
        }
    
    @staticmethod
    def _get_grade(score: float) -> str:
        """점수에 따른 등급 반환"""
        for grade, threshold in DesignQualityScorer.GRADE_THRESHOLDS.items():
            if score >= threshold:
                return grade
        return 'D'
    
    @staticmethod
    def _generate_recommendations(categories: Dict) -> List[str]:
        """개선 권장사항 생성"""
        recommendations = []
        
        for cat_name, cat_data in categories.items():
            if cat_data["score"] < 70:  # 70점 미만인 항목
                recommendations.extend(cat_data.get("issues", []))
        
        # 상위 5개만 반환
        return recommendations[:5]
    
    @staticmethod
    def _generate_summary(total_score: float, grade: str, categories: Dict) -> Dict[str, Any]:
        """전체 요약 생성"""
        # 가장 약한 부분 찾기
        weakest = min(categories.items(), key=lambda x: x[1]["score"])
        
        # 가장 강한 부분 찾기
        strongest = max(categories.items(), key=lambda x: x[1]["score"])
        
        category_names = {
            "electrical_integrity": "전기적 무결성",
            "component_selection": "부품 선택",
            "design_complexity": "설계 복잡도",
            "manufacturability": "제조 용이성",
            "maintainability": "유지보수성"
        }
        
        return {
            "total_score": round(total_score, 1),
            "grade": grade,
            "grade_description": DesignQualityScorer._get_grade_description(grade),
            "weakest_category": {
                "name": category_names.get(weakest[0], weakest[0]),
                "score": weakest[1]["score"]
            },
            "strongest_category": {
                "name": category_names.get(strongest[0], strongest[0]),
                "score": strongest[1]["score"]
            }
        }
    
    @staticmethod
    def _get_grade_description(grade: str) -> str:
        """등급 설명"""
        descriptions = {
            'S': "탁월함 - 대부분의 측면에서 매우 우수한 설계",
            'A': "우수함 - 대부분의 측면에서 좋은 설계",
            'B': "양호함 - 기본적인 요구사항 충족",
            'C': "개선 필요 - 여러 문제점 개선 권장",
            'D': "미흡함 - 대대적인 재설계 필요"
        }
        return descriptions.get(grade, "평가 불가")


def calculate_design_quality(analysis_result: Dict[str, Any]) -> Dict[str, Any]:
    """
    회로 설계 품질 점수 계산 (편의 함수)
    
    Args:
        analysis_result: circuit_analyzer.analyze_circuit_file()의 결과
    
    Returns:
        품질 점수 및 평가 결과
    """
    return DesignQualityScorer.calculate_quality_score(analysis_result)