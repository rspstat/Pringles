"""
KiCad CLI 연동 서비스
KiCad ERC(Electrical Rule Check) 및 DRC(Design Rule Check) 실행
"""
import subprocess
import json
import os
import tempfile
from typing import Dict, Any, Optional
from datetime import datetime


class KicadERCService:
    """KiCad CLI를 이용한 회로 검증 서비스"""
    
    # KiCad CLI 경로 (OS별로 다를 수 있음)
    KICAD_CLI_PATHS = [
        'kicad-cli',  # PATH에 있는 경우
        '/usr/bin/kicad-cli',  # Linux
        '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli',  # macOS
        r'C:\Program Files\KiCad\8.0\bin\kicad-cli.exe',  # Windows KiCad 8
        r'C:\Program Files\KiCad\7.0\bin\kicad-cli.exe',  # Windows KiCad 7
    ]
    
    def __init__(self):
        self.kicad_cli_path = self._find_kicad_cli()
    
    def _find_kicad_cli(self) -> Optional[str]:
        """KiCad CLI 실행 파일 찾기"""
        for path in self.KICAD_CLI_PATHS:
            try:
                result = subprocess.run(
                    [path, '--version'],
                    capture_output=True,
                    text=True,
                    timeout=5,
                    encoding='utf-8',
                    errors='replace'
                )
                if result.returncode == 0:
                    print(f"✅ KiCad CLI 발견: {path}")
                    print(f"   버전: {result.stdout.strip()}")
                    return path
            except (FileNotFoundError, subprocess.TimeoutExpired):
                continue
        
        print("⚠️ KiCad CLI를 찾을 수 없습니다")
        return None
    
    def is_available(self) -> bool:
        """KiCad CLI 사용 가능 여부"""
        return self.kicad_cli_path is not None
    
    def run_erc(self, file_path: str, output_format: str = 'json') -> Dict[str, Any]:
        """
        ERC (Electrical Rule Check) 실행
        
        Args:
            file_path: .kicad_sch 파일 경로
            output_format: 'json' 또는 'report'
        
        Returns:
            {
                "success": bool,
                "violations": [...],
                "summary": {...},
                "raw_output": str
            }
        """
        if not self.is_available():
            return {
                "success": False,
                "error": "KiCad CLI가 설치되어 있지 않습니다",
                "install_guide": self._get_install_guide()
            }
        
        if not os.path.exists(file_path):
            return {
                "success": False,
                "error": f"파일을 찾을 수 없습니다: {file_path}"
            }
        
        try:
            # 임시 출력 파일 생성
            with tempfile.NamedTemporaryFile(
                mode='w',
                suffix='.json' if output_format == 'json' else '.rpt',
                delete=False
            ) as tmp_file:
                output_path = tmp_file.name
            
            # ERC 실행
            cmd = [
                self.kicad_cli_path,
                'sch', 'erc',
                file_path,
                '-o', output_path,
            ]
            
            if output_format == 'json':
                cmd.extend(['--format', 'json'])
            
            print(f"🔍 ERC 실행: {' '.join(cmd)}")
            
            # 환경변수에 UTF-8 강제 설정
            env = os.environ.copy()
            env['PYTHONIOENCODING'] = 'utf-8'
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=60,
                encoding='utf-8',
                errors='replace',
                env=env
            )
            
            # 결과 파싱
            erc_result = {
                "success": True,
                "returncode": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "executed_at": datetime.now().isoformat()
            }
            
            # 출력 파일 읽기
            if os.path.exists(output_path):
                with open(output_path, 'r', encoding='utf-8') as f:
                    if output_format == 'json':
                        try:
                            erc_data = json.load(f)
                            erc_result["violations"] = erc_data.get("violations", [])
                            erc_result["summary"] = self._summarize_erc(erc_data)
                        except json.JSONDecodeError:
                            erc_result["raw_output"] = f.read()
                    else:
                        erc_result["raw_output"] = f.read()
                
                # 임시 파일 삭제
                os.unlink(output_path)
            
            return erc_result
        
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "error": "ERC 실행 시간 초과 (60초)"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"ERC 실행 오류: {str(e)}"
            }
    
    def run_drc(self, file_path: str, output_format: str = 'json') -> Dict[str, Any]:
        """
        DRC (Design Rule Check) 실행 - PCB 파일용
        
        Args:
            file_path: .kicad_pcb 파일 경로
            output_format: 'json' 또는 'report'
        
        Returns:
            {
                "success": bool,
                "violations": [...],
                "summary": {...}
            }
        """
        if not self.is_available():
            return {
                "success": False,
                "error": "KiCad CLI가 설치되어 있지 않습니다",
                "install_guide": self._get_install_guide()
            }
        
        if not os.path.exists(file_path):
            return {
                "success": False,
                "error": f"파일을 찾을 수 없습니다: {file_path}"
            }
        
        try:
            with tempfile.NamedTemporaryFile(
                mode='w',
                suffix='.json' if output_format == 'json' else '.rpt',
                delete=False
            ) as tmp_file:
                output_path = tmp_file.name
            
            cmd = [
                self.kicad_cli_path,
                'pcb', 'drc',
                file_path,
                '-o', output_path,
            ]
            
            if output_format == 'json':
                cmd.extend(['--format', 'json'])
            
            print(f"🔍 DRC 실행: {' '.join(cmd)}")
            
            # 환경변수에 UTF-8 강제 설정
            env = os.environ.copy()
            env['PYTHONIOENCODING'] = 'utf-8'
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120,  # PCB는 더 오래 걸릴 수 있음
                encoding='utf-8',  # 🆕 추가
                errors='replace',   # 🆕 디코딩 오류 무시
                env=env
            )
            
            drc_result = {
                "success": True,
                "returncode": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "executed_at": datetime.now().isoformat()
            }
            
            if os.path.exists(output_path):
                with open(output_path, 'r', encoding='utf-8') as f:
                    if output_format == 'json':
                        try:
                            drc_data = json.load(f)
                            drc_result["violations"] = drc_data.get("violations", [])
                            drc_result["unconnected"] = drc_data.get("unconnected_items", [])
                            drc_result["summary"] = self._summarize_drc(drc_data)
                        except json.JSONDecodeError:
                            drc_result["raw_output"] = f.read()
                    else:
                        drc_result["raw_output"] = f.read()
                
                os.unlink(output_path)
            
            return drc_result
        
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "error": "DRC 실행 시간 초과 (120초)"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"DRC 실행 오류: {str(e)}"
            }
    
    def run_erc_from_content(self, content: str, filename: str = "temp.kicad_sch") -> Dict[str, Any]:
        """
        파일 내용으로 ERC 실행 (업로드된 파일용)
        
        Args:
            content: .kicad_sch 파일 내용
            filename: 임시 파일명
        
        Returns:
            ERC 결과
        """
        try:
            # 임시 파일 생성
            with tempfile.NamedTemporaryFile(
                mode='w',
                suffix='.kicad_sch',
                delete=False,
                encoding='utf-8'
            ) as tmp_file:
                tmp_file.write(content)
                tmp_path = tmp_file.name
            
            # ERC 실행
            result = self.run_erc(tmp_path)
            result["original_filename"] = filename
            
            # 임시 파일 삭제
            os.unlink(tmp_path)
            
            return result
        
        except Exception as e:
            return {
                "success": False,
                "error": f"임시 파일 생성 오류: {str(e)}"
            }
    
    def _summarize_erc(self, erc_data: Dict) -> Dict[str, Any]:
        """ERC 결과 요약"""
        violations = erc_data.get("violations", [])
        
        # 심각도별 분류
        by_severity = {}
        by_type = {}
        
        for v in violations:
            severity = v.get("severity", "unknown")
            v_type = v.get("type", "unknown")
            
            by_severity[severity] = by_severity.get(severity, 0) + 1
            by_type[v_type] = by_type.get(v_type, 0) + 1
        
        return {
            "total_violations": len(violations),
            "by_severity": by_severity,
            "by_type": by_type,
            "has_errors": by_severity.get("error", 0) > 0,
            "has_warnings": by_severity.get("warning", 0) > 0
        }
    
    def _summarize_drc(self, drc_data: Dict) -> Dict[str, Any]:
        """DRC 결과 요약"""
        violations = drc_data.get("violations", [])
        unconnected = drc_data.get("unconnected_items", [])
        
        by_severity = {}
        by_type = {}
        
        for v in violations:
            severity = v.get("severity", "unknown")
            v_type = v.get("type", "unknown")
            
            by_severity[severity] = by_severity.get(severity, 0) + 1
            by_type[v_type] = by_type.get(v_type, 0) + 1
        
        return {
            "total_violations": len(violations),
            "unconnected_count": len(unconnected),
            "by_severity": by_severity,
            "by_type": by_type,
            "has_errors": by_severity.get("error", 0) > 0
        }
    
    def _get_install_guide(self) -> str:
        """KiCad 설치 가이드"""
        return """
KiCad CLI 설치 방법:

[Windows]
1. https://www.kicad.org/download/windows/ 에서 KiCad 8.0+ 설치
2. 설치 시 'Command Line Tools' 옵션 선택
3. 환경변수 PATH에 추가: C:\\Program Files\\KiCad\\8.0\\bin

[macOS]
1. https://www.kicad.org/download/macos/ 에서 KiCad 설치
2. 터미널에서: /Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli --version

[Linux]
1. sudo apt install kicad  (Ubuntu/Debian)
2. sudo dnf install kicad  (Fedora)
3. kicad-cli --version 으로 확인
"""
    
    def compare_with_internal(
        self, 
        internal_result: Dict[str, Any], 
        erc_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        내부 분석 결과와 KiCad ERC 결과 비교
        
        Args:
            internal_result: circuit_analyzer의 결과
            erc_result: run_erc의 결과
        
        Returns:
            {
                "match_rate": float,
                "internal_only": [...],
                "kicad_only": [...],
                "matched": [...]
            }
        """
        if not erc_result.get("success"):
            return {
                "success": False,
                "error": "KiCad ERC 결과가 없습니다"
            }
        
        internal_errors = internal_result.get("validation", {}).get("errors", [])
        kicad_violations = erc_result.get("violations", [])
        
        # 간단한 비교 (위치 기반)
        internal_locations = set(e.get("location", "") for e in internal_errors)
        kicad_locations = set()
        
        for v in kicad_violations:
            # KiCad violation에서 위치 추출
            items = v.get("items", [])
            for item in items:
                ref = item.get("symbol", {}).get("reference", "")
                if ref:
                    kicad_locations.add(ref)
        
        matched = internal_locations & kicad_locations
        internal_only = internal_locations - kicad_locations
        kicad_only = kicad_locations - internal_locations
        
        total = len(internal_locations | kicad_locations)
        match_rate = len(matched) / total if total > 0 else 1.0
        
        return {
            "success": True,
            "match_rate": round(match_rate * 100, 1),
            "matched_count": len(matched),
            "internal_only_count": len(internal_only),
            "kicad_only_count": len(kicad_only),
            "matched": list(matched),
            "internal_only": list(internal_only),
            "kicad_only": list(kicad_only),
            "comparison_note": "위치(reference) 기반 단순 비교입니다"
        }


# 싱글톤 인스턴스
_kicad_service = None

def get_kicad_service() -> KicadERCService:
    """KiCad 서비스 인스턴스 반환"""
    global _kicad_service
    if _kicad_service is None:
        _kicad_service = KicadERCService()
    return _kicad_service


# 편의 함수들
def run_kicad_erc(file_path: str) -> Dict[str, Any]:
    """ERC 실행 (편의 함수)"""
    return get_kicad_service().run_erc(file_path)

def run_kicad_drc(file_path: str) -> Dict[str, Any]:
    """DRC 실행 (편의 함수)"""
    return get_kicad_service().run_drc(file_path)

def is_kicad_available() -> bool:
    """KiCad CLI 사용 가능 여부"""
    return get_kicad_service().is_available()
