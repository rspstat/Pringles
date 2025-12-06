from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Request
from typing import List
from app.database.supabase_db import get_supabase
from app.services.circuit_service import (
    process_circuit_files, 
    register_uploaded_file,
    get_registered_files,
    check_hierarchical_completeness,
    merge_hierarchical_files
)
from app.services.kicad_parser import detect_hierarchical_sheets
import uuid, os, json
from datetime import datetime

# ✅ 슬래시 문제 해결을 위해 prefix만 설정하고, 아래 라우터에는 ""(빈 문자열) 사용
router = APIRouter(prefix="/upload", tags=["upload"])

@router.post("/")
async def upload_files(
    request: Request,
    room_id: str = Form(...),
    files: List[UploadFile] = File(None)
):
    """
    파일 리스트 업로드 -> 텍스트 추출 -> 통합 분석(Service) -> DB 저장
    """
    supabase = get_supabase()
    
    # 분석을 위한 텍스트 내용 담을 변수
    sch_content = None
    sch_files = []  # (filename, content)
    pcb_content = None
    sch_found = False
    pcb_found = False
    
    # DB에 저장할 '대표 파일' 정보
    main_file = None      
    main_path = ""        
    main_url = ""         
    main_size = None
    
    # If files was not provided (client used a different field name), try to extract any UploadFile from the raw form
    # If FastAPI provided a single UploadFile instead of list, normalize
    if files and not isinstance(files, (list, tuple)):
        files = [files]

    if not files:
        form = await request.form()
        # debugging: print form keys and values (filenames)
        try:
            keys = list(form.keys())
            print('Upload form keys:', keys)
        except Exception:
            print('Upload form: (could not list keys)')

        extracted = []
        # Use multi_items to preserve duplicate keys for multiple files
        try:
            for k, v in form.multi_items():
                # v for files will usually have a 'filename' attribute
                fn = getattr(v, 'filename', None)
                if fn:
                    print(f"Found file field - key: {k}, filename: {fn}")
                    extracted.append(v)
        except Exception:
            # Fallback: iterate items and detect UploadFile-like objects
            for k, v in form.items():
                fn = getattr(v, 'filename', None)
                if fn:
                    print(f"Found file field (fallback) - key: {k}, filename: {fn}")
                    extracted.append(v)

        files = extracted

    # 1. 파일 순회 (텍스트 추출 및 분류)
    for file in files:
        # [중요] 파일 내용 읽기
        content_bytes = await file.read()

        # 텍스트 디코딩 (회로 분석용)
        text_content = ""
        try:
            text_content = content_bytes.decode("utf-8")
        except UnicodeDecodeError:
            try:
                text_content = content_bytes.decode("cp949") # 한글 윈도우 대응
            except:
                text_content = "" # 바이너리거나 읽을 수 없음

        # 확장자 확인 및 분류
        filename = file.filename.lower()

        # decide main file by extension preference
        if filename.endswith(".kicad_sch") or filename.endswith(".sch"):
            sch_content = text_content
            sch_files.append((file.filename, text_content))
            sch_found = True
            if not main_file:
                main_file = file.filename
                main_size = len(content_bytes)

        elif filename.endswith(".kicad_pcb") or filename.endswith(".brd"):
            pcb_content = text_content
            pcb_found = True
            if not main_file:
                main_file = file.filename
                main_size = len(content_bytes)

        # 2. Supabase Storage에 물리 파일 업로드
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        unique_id = str(uuid.uuid4())[:8]

        # 한글 파일명 등을 위해 safe한 이름 생성 (선택사항)
        safe_filename = f"{timestamp}_{unique_id}_{file.filename}"
        path = f"{room_id}/{safe_filename}"

        try:
            supabase.storage.from_("circuit-files").upload(
                path,
                content_bytes,
                file_options={"content-type": file.content_type or "application/octet-stream"}
            )

            # 메인 파일이라면 경로와 URL 저장해두기 (나중에 DB 넣을 때 씀)
            if main_file and file.filename == main_file:
                main_path = path
                main_url = supabase.storage.from_("circuit-files").get_public_url(path)

        except Exception as e:
            print(f"Storage 업로드 에러 ({file.filename}): {e}")
            # Storage 에러가 나도 분석은 계속 진행

    # 3. 분석 실행 (회로도나 PCB가 하나라도 있어야 함)
    if not sch_found and not pcb_found:
        return {"success": False, "message": "분석 가능한 KiCad 파일이 없습니다."}

    print(f"[DEBUG] Starting analysis - sch_found: {sch_found}, pcb_found: {pcb_found}")
    
    # 🆕 계층 구조 감지 (회로도만)
    hierarchy_info = None
    is_hierarchical = False
    if sch_found:
        # 루트 후보 선택: 실제 계층 시트가 있는 파일을 우선
        root_content = None
        root_filename = None
        for fname, fcontent in sch_files:
            info = detect_hierarchical_sheets(fcontent)
            if info.get("is_hierarchical"):
                hierarchy_info = info
                is_hierarchical = True
                root_content = fcontent
                root_filename = fname
                break
        # 계층 정보가 없으면 첫 번째 SCH를 루트로 사용
        if not root_content and sch_files:
            root_filename, root_content = sch_files[0]
            hierarchy_info = detect_hierarchical_sheets(root_content)
            is_hierarchical = hierarchy_info.get("is_hierarchical", False)

        sch_content = root_content  # 이후 로직에서 사용할 루트 콘텐츠 갱신

        print(f"[DEBUG] Hierarchical sheets detected: {hierarchy_info}")
        print(f"[DEBUG] is_hierarchical: {is_hierarchical}, root_filename: {root_filename}")
        
        # 🆕 파일을 저장소에 등록
        if sch_files:
            for fname, fcontent in sch_files:
                register_uploaded_file(room_id, fname, fcontent)
    
    # 🆕 계층 구조 파일 완성도 확인
    hierarchical_status = None
    if is_hierarchical:
        required_sheets = hierarchy_info.get("required_sheets", [])
        hierarchical_status = check_hierarchical_completeness(room_id, required_sheets)
        print(f"[DEBUG] Hierarchical status: {hierarchical_status}")
        
        # 모든 하위 파일이 도착하면 병합 분석 수행
        if hierarchical_status["ready_for_merge"]:
            print(f"[DEBUG] All hierarchical files present - performing merge analysis")
            analysis_result = await merge_hierarchical_files(room_id, sch_content, required_sheets)
        else:
            print(f"[DEBUG] Missing hierarchical files - performing partial analysis")
            # 현재 파일만으로 먼저 분석
            analysis_result = await process_circuit_files(sch_content if sch_found else None, pcb_content if pcb_found else None)
    else:
        # 단일 파일 분석
        print(f"[DEBUG] Single file analysis (not hierarchical)")
        analysis_result = await process_circuit_files(sch_content if sch_found else None, pcb_content if pcb_found else None)

        # 🆕 다른 업로드로 이미 등록된 계층 루트가 있는지 확인하고, 모든 시트가 모였으면 병합 분석 시도
        try:
            registered_files = get_registered_files(room_id)
            root_file = None
            root_content = None
            required_sheets = []

            # 계층 루트 탐색
            for filename, content in registered_files.items():
                if filename.endswith('.kicad_sch'):
                    info = detect_hierarchical_sheets(content)
                    if info.get("is_hierarchical"):
                        root_file = filename
                        root_content = content
                        required_sheets = info.get("required_sheets", [])
                        break

            if root_content and required_sheets:
                completeness = check_hierarchical_completeness(room_id, required_sheets)
                print(f"[DEBUG] Post-upload completeness check: {completeness}")

                if completeness.get("ready_for_merge"):
                    print(f"[DEBUG] Triggering hierarchical merge after additional uploads")
                    analysis_result = await merge_hierarchical_files(room_id, root_content, required_sheets)
                    analysis_result["hierarchical_warning"] = {
                        "is_hierarchical": True,
                        "status": completeness,
                        "message": f"모든 계층 파일을 수집했습니다. 통합 분석을 수행했습니다.",
                        "required_sheets": required_sheets,
                        "sheet_count": len(required_sheets),
                        "missing_files": [],
                        "note": "✅ 모든 계층 파일을 수집했습니다. 통합 분석을 수행했습니다."
                    }
                else:
                    # 아직 부족하면 경고 정보만 덧붙임
                    analysis_result["hierarchical_warning"] = {
                        "is_hierarchical": True,
                        "status": completeness,
                        "message": f"⏳ {len(completeness.get('missing_files', []))}개 파일이 아직 필요합니다.",
                        "required_sheets": required_sheets,
                        "sheet_count": len(required_sheets),
                        "missing_files": completeness.get("missing_files", []),
                        "note": "📌 하위 파일을 모두 업로드하면 통합 분석을 재시도합니다."
                    }
        except Exception as e:
            print(f"[WARN] Post-upload hierarchical merge check failed: {e}")
    
    # 🆕 계층 구조 경고/상태 정보를 분석 결과에 포함하고, 누락 시트가 있으면 상태를 'warning'으로 강등
    def _inject_missing_sheet_issue(result, missing_files, required_sheets, reason: str = "missing_sheets"):
        if not result:
            return
        validation = result.setdefault("validation", {"logical_errors": {}, "structural_errors": {}, "summary": {"error_count": 0, "warning_count": 0}})
        logical_errors = validation.setdefault("logical_errors", {})
        summary_v = validation.setdefault("summary", {})

        issue = {
            "type": "hierarchy_missing_sheets",
            "category": "logical",
            "subcategory": "hierarchy",
            "severity": "warning",
            "title": "계층 하위 시트 누락" if reason == "missing_sheets" else "회로 부품 없음",
            "message": f"{len(missing_files)}개 시트가 누락되었습니다: {', '.join(missing_files)}" if reason == "missing_sheets" else "회로도에서 부품을 찾을 수 없습니다.",
            "suggestion": "누락된 시트를 업로드한 뒤 다시 분석하세요." if reason == "missing_sheets" else "유효한 회로도 파일(.kicad_sch)을 업로드하세요.",
            "location": "root schematic",
            "impact": "정확한 연결성/오류 검증 불가",
            "source": "hierarchy-check"
        }
        logical_errors.setdefault("hierarchy", []).append(issue)
        summary_v["warning_count"] = summary_v.get("warning_count", 0) + 1
        summary_v["overall_status"] = "warning"

        # Top-level summary와 동기화
        summary_top = result.setdefault("summary", {})
        summary_top["warning_count"] = max(summary_top.get("warning_count", 0), summary_v.get("warning_count", 0))
        summary_top["error_count"] = max(summary_top.get("error_count", 0), summary_v.get("error_count", 0))
        summary_top["overall_status"] = "warning"

        # 품질 점수도 차단
        if "quality_score" in result and isinstance(result.get("quality_score"), dict):
            result["quality_score"].update({
                "success": False,
                "grade": "N/A",
                "total_score": 0,
                "note": "계층 시트 누락으로 평가 불가"
            })

    if hierarchy_info and is_hierarchical:
        print(f"[DEBUG] Adding hierarchical_warning to response")
        missing_files = hierarchical_status.get("missing_files") if hierarchical_status else []
        analysis_result["hierarchical_warning"] = {
            "is_hierarchical": True,
            "status": hierarchical_status,
            "message": hierarchy_info.get("message"),
            "required_sheets": hierarchy_info.get("required_sheets"),
            "sheet_count": hierarchy_info.get("sheet_count"),
            "missing_files": missing_files,
            "note": "📌 하위 파일들을 함께 업로드하면 더 정확한 분석이 가능합니다." if hierarchical_status and not hierarchical_status.get("ready_for_merge") else "✅ 모든 계층 파일을 수집했습니다. 통합 분석을 수행했습니다."
        }

        # 누락된 시트가 있으면 상태를 경고로 강등
        if missing_files:
            _inject_missing_sheet_issue(analysis_result, missing_files, hierarchy_info.get("required_sheets", []))
    else:
        print(f"[DEBUG] No hierarchical_warning (is_hierarchical={is_hierarchical})")

    # 🆕 부품이 전혀 없을 때도 정상으로 보이지 않도록 경고 추가
    parsed_parts = analysis_result.get("parsed_data", {}).get("parts", []) if analysis_result else []
    if parsed_parts is not None and len(parsed_parts) == 0:
        _inject_missing_sheet_issue(analysis_result, [], [], reason="no_parts")
        analysis_result.setdefault("summary", {}).update({"overall_status": "warning"})
    
    print(f"[DEBUG] Analysis complete - result keys: {list(analysis_result.keys())}")
    print(f"[DEBUG] Has hierarchical_warning: {'hierarchical_warning' in analysis_result}")

    # 4. DB 저장 (메인 파일 기준 1건만 저장)
    if main_file:
        try:
            # 요약 정보 안전하게 가져오기 (get 사용)
            summary = analysis_result.get("summary", {})
            
            db_data = {
                "room_id": room_id,
                "file_name": main_file,
                "file_path": main_path,
                "file_size": main_size,
                "file_type": "circuit",
                "storage_url": main_url,
                "analysis_result": json.dumps(analysis_result, ensure_ascii=False),
                
                # 통계 정보 저장
                "has_errors": summary.get("error_count", 0) > 0,
                "error_count": summary.get("error_count", 0),
                "warning_count": summary.get("warning_count", 0),
                "critical_count": summary.get("critical_count", 0)
            }
            
            res = supabase.table("uploaded_files").insert(db_data).execute()
            
            response_data = {
                "success": True,
                "data": {
                    "id": res.data[0]["id"],
                    "analysis": analysis_result
                }
            }
            
            print(f"[DEBUG] 최종 응답 - success: {response_data['success']}")
            print(f"[DEBUG] 최종 응답 - data.id: {response_data['data']['id']}")
            print(f"[DEBUG] 최종 응답 - data.analysis keys: {list(response_data['data']['analysis'].keys())}")
            
            return response_data
        except Exception as e:
            print(f"DB 저장 실패: {e}")
            # DB 저장은 실패했어도 유저는 결과를 봐야 함
            return {
                "success": True,
                "message": "분석 완료 (저장 실패)",
                "data": {"analysis": analysis_result}
            }
    
    return {"success": False, "message": "처리 실패"}


@router.get("/room/{room_id}")
async def get_room_files(room_id: str):
    """
    특정 채팅방에 업로드된 파일 목록 조회
    """
    try:
        supabase = get_supabase()
        
        response = supabase.table('uploaded_files')\
            .select('id, file_name, file_type, file_size, uploaded_at, storage_url, analysis_result')\
            .eq('room_id', room_id)\
            .order('uploaded_at', desc=True)\
            .execute()
        
        files = []
        for file in response.data:
            # 분석 결과 파싱 (필요시)
            analysis_data = file.get('analysis_result')
            if isinstance(analysis_data, str):
                try:
                    analysis_data = json.loads(analysis_data)
                except:
                    analysis_data = None
            
            files.append({
                'id': file.get('id'),
                'name': file.get('file_name'),
                'display_name': file.get('file_name'),
                'file_type': file.get('file_type'),
                'file_size': file.get('file_size'),
                'uploaded_at': file.get('uploaded_at'),
                'storage_url': file.get('storage_url'),
                'analysis_result': analysis_data,  # 🆕 분석 데이터 포함
                'has_analysis': analysis_data is not None
            })
        
        return {"success": True, "data": files}
    except Exception as e:
        print(f"파일 목록 조회 실패: {e}")
        return {"success": False, "error": str(e), "data": []}


@router.post("/submit-hierarchical/{room_id}")
async def submit_hierarchical_sheets(
    room_id: str,
    files: List[UploadFile] = File(None)
):
    """
    🆕 계층 구조 파일 추가 업로드 (하위 시트 파일들)
    
    이전에 감지된 계층 구조에 필요한 하위 파일들을 업로드 받고,
    모든 파일이 도착하면 병합 분석을 수행함
    """
    if not files:
        return {"success": False, "message": "제출할 파일이 없습니다"}
    
    try:
        # 하위 파일들 저장소에 등록
        for file in files:
            content_bytes = await file.read()
            text_content = ""
            try:
                text_content = content_bytes.decode("utf-8")
            except UnicodeDecodeError:
                try:
                    text_content = content_bytes.decode("cp949")
                except:
                    continue
            
            register_uploaded_file(room_id, file.filename, text_content)
            print(f"[DEBUG] Hierarchical file submitted: {file.filename}")
        
        # 🆕 Supabase Storage에도 업로드
        supabase = get_supabase()
        for file in files:
            await file.seek(0)  # 파일 포인터 리셋
            content_bytes = await file.read()
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            unique_id = str(uuid.uuid4())[:8]
            safe_filename = f"{timestamp}_{unique_id}_{file.filename}"
            path = f"{room_id}/{safe_filename}"
            
            try:
                supabase.storage.from_("circuit-files").upload(
                    path,
                    content_bytes,
                    file_options={"content-type": file.content_type or "application/octet-stream"}
                )
            except Exception as e:
                print(f"Storage 업로드 에러 ({file.filename}): {e}")
        
        # 🆕 병합 분석 수행
        # 현재 저장된 파일들 조회
        registered_files = get_registered_files(room_id)
        print(f"[DEBUG] Registered files in room {room_id}: {list(registered_files.keys())}")
        
        # root 파일 찾기: 계층 시트가 실제로 정의된 파일 우선
        root_file = None
        root_content = None
        for filename, content in registered_files.items():
            if filename.endswith('.kicad_sch'):
                info = detect_hierarchical_sheets(content)
                if info.get("is_hierarchical"):
                    root_file = filename
                    root_content = content
                    print(f"[DEBUG] Found hierarchical root file: {filename}")
                    break
        # 계층 정보가 없는 경우 첫 번째 .kicad_sch를 fallback으로 사용
        if not root_content:
            for filename, content in registered_files.items():
                if filename.endswith('.kicad_sch'):
                    root_file = filename
                    root_content = content
                    print(f"[DEBUG] Fallback root file: {filename}")
                    break
        
        if root_content and len(registered_files) > 1:
            # 하위 파일이 있으므로 병합 분석 수행
            hierarchy_info = detect_hierarchical_sheets(root_content)
            required_sheets = hierarchy_info.get("required_sheets", [])
            
            print(f"[DEBUG] Performing hierarchical merge analysis")
            print(f"[DEBUG] Root file: {root_file}")
            print(f"[DEBUG] Required sheets: {required_sheets}")
            
            # 모든 필요한 파일이 있는지 확인
            completeness = check_hierarchical_completeness(room_id, required_sheets)
            print(f"[DEBUG] Hierarchical completeness: {completeness}")
            
            # 병합 분석 수행
            if completeness.get("ready_for_merge"):
                analysis_result = await merge_hierarchical_files(room_id, root_content, required_sheets)
                print(f"[DEBUG] Merge analysis completed")
                
                # ✅ 핵심: 병합 결과를 DB에 저장
                if analysis_result.get("success"):
                    try:
                        # room_id와 root 파일명으로 메인 파일 찾기
                        file_response = supabase.table('uploaded_files')\
                            .select('*')\
                            .eq('room_id', room_id)\
                            .eq('file_name', root_file)\
                            .execute()
                        
                        if file_response.data:
                            main_file_id = file_response.data[0]['id']
                            
                            # 병합된 분석 결과로 업데이트
                            summary = analysis_result.get("summary", {})
                            update_data = {
                                'analysis_result': json.dumps(analysis_result, ensure_ascii=False),
                                'has_errors': summary.get('error_count', 0) > 0,
                                'error_count': summary.get('error_count', 0),
                                'warning_count': summary.get('warning_count', 0),
                                'critical_count': summary.get('critical_count', 0)
                            }
                            
                            supabase.table('uploaded_files')\
                                .update(update_data)\
                                .eq('id', main_file_id)\
                                .execute()
                            
                            print(f"✅ 병합 결과 DB 저장 완료 - file_id: {main_file_id}")
                    except Exception as db_error:
                        print(f"⚠️ DB 업데이트 실패 (분석 결과는 반환): {db_error}")
                
                return {
                    "success": True,
                    "message": "✅ 모든 계층 파일이 수집되었습니다. 통합 분석을 완료했습니다.",
                    "files_uploaded": len(files) if files else 0,
                    "analysis": analysis_result
                }
            else:
                print(f"[DEBUG] Missing files: {completeness.get('missing_files')}")
                return {
                    "success": True,
                    "message": f"⏳ {len(completeness.get('missing_files', []))}개 파일이 아직 필요합니다.",
                    "files_uploaded": len(files) if files else 0,
                    "missing_files": completeness.get("missing_files")
                }
        
        return {
            "success": True,
            "message": "하위 파일들이 업로드되었습니다",
            "files_uploaded": len(files) if files else 0
        }
    except Exception as e:
        print(f"하위 파일 업로드 실패: {e}")
        import traceback
        traceback.print_exc()
        return {"success": False, "error": str(e)}