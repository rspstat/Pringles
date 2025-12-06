const API_BASE_URL = 'http://localhost:8000/api';

// 채팅방 생성
export const createChatRoom = async (name, description = '') => {
  try {
    const response = await fetch(`${API_BASE_URL}/chat/rooms`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ name, description })
    });
    
    if (!response.ok) {
      throw new Error('채팅방 생성 실패');
    }
    
    return await response.json();
  } catch (error) {
    console.error('채팅방 생성 에러:', error);
    throw error;
  }
};

// 채팅방 목록 조회
export const getChatRooms = async () => {
  try {
    const response = await fetch(`${API_BASE_URL}/chat/rooms`);
    
    if (!response.ok) {
      throw new Error('채팅방 목록 조회 실패');
    }
    
    return await response.json();
  } catch (error) {
    console.error('채팅방 목록 조회 에러:', error);
    throw error;
  }
};

// 메시지 전송
export const sendMessage = async (roomId, message) => {
  try {
    const response = await fetch(`${API_BASE_URL}/chat/message`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        room_id: roomId,
        message
      })
    });
    
    if (!response.ok) {
      throw new Error('메시지 전송 실패');
    }
    
    return await response.json();
  } catch (error) {
    console.error('메시지 전송 에러:', error);
    throw error;
  }
};

// 기존 sendMessage 아래에 추가
export const sendMessageStream = async (roomId, message, onChunk) => {
  try {
    const response = await fetch(`${API_BASE_URL}/chat/message/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        room_id: roomId,
        message
      })
    });
    
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      
      const chunk = decoder.decode(value);
      const lines = chunk.split('\n');
      
      for (const line of lines) {
        if (line.startsWith('data: ')) {
          const data = JSON.parse(line.slice(6));
          if (data.text) {
            onChunk(data.text);
          }
          if (data.done) {
            return;
          }
        }
      }
    }
  } catch (error) {
    console.error('스트리밍 에러:', error);
    throw error;
  }
};

// 메시지 조회
export const getMessages = async (roomId) => {
  try {
    const response = await fetch(`${API_BASE_URL}/chat/messages/${roomId}`);
    
    if (!response.ok) {
      throw new Error('메시지 조회 실패');
    }
    
    return await response.json();
  } catch (error) {
    console.error('메시지 조회 에러:', error);
    throw error;
  }
};

// 파일 업로드
export const uploadFile = async (roomId, file) => {
  try {
    const formData = new FormData();
    formData.append('room_id', roomId);
    formData.append('file', file);
    
    const response = await fetch(`${API_BASE_URL}/upload`, {
      method: 'POST',
      body: formData
    });
    
    if (!response.ok) {
      throw new Error('파일 업로드 실패');
    }
    
    return await response.json();
  } catch (error) {
    console.error('파일 업로드 에러:', error);
    throw error;
  }
};

// 채팅방의 파일 목록 조회
export const getRoomFiles = async (roomId) => {
  try {
    const response = await fetch(`${API_BASE_URL}/upload/room/${roomId}`);
    
    if (!response.ok) {
      throw new Error('파일 목록 조회 실패');
    }
    
    return await response.json();
  } catch (error) {
    console.error('파일 목록 조회 에러:', error);
    return { success: false, data: [] };
  }
};

// 채팅방 삭제
export const deleteChatRoom = async (roomId) => {
  try {
    const response = await fetch(`${API_BASE_URL}/chat/rooms/${roomId}`, {
      method: 'DELETE',
    });
    
    if (!response.ok) {
      throw new Error('채팅방 삭제 실패');
    }
    
    return await response.json();
  } catch (error) {
    console.error('채팅방 삭제 에러:', error);
    throw error;
  }
};

// 채팅방 이름 업데이트
export const updateChatRoomName = async (roomId, name) => {
  try {
    const response = await fetch(`${API_BASE_URL}/chat/rooms/${roomId}`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ name })
    });
    
    if (!response.ok) {
      throw new Error('채팅방 이름 업데이트 실패');
    }
    
    return await response.json();
  } catch (error) {
    console.error('채팅방 이름 업데이트 에러:', error);
    throw error;
  }
};

// 저장소 파일 조회
export const getStorageFiles = async () => {
  try {
    const response = await fetch(`${API_BASE_URL}/storage/files`);
    return await response.json();
  } catch (error) {
    console.error('파일 목록 조회 실패:', error);
    return { success: false, error: error.message, data: [] };
  }
};

// 파일 내용 조회
export const getFileContent = async (fileId) => {  // filePath → fileId
  try {
    const response = await fetch(`${API_BASE_URL}/storage/files/${fileId}/content`);
    return await response.json();
  } catch (error) {
    console.error('파일 내용 조회 실패:', error);
    return { success: false, error: error.message };
  }
};

// 파일 분석 데이터 조회
export const getFileAnalysis = async (fileId) => {
  try {
    const response = await fetch(`${API_BASE_URL}/storage/files/${fileId}/analysis`);
    return await response.json();
  } catch (error) {
    console.error('파일 분석 조회 실패:', error);
    return { success: false, error: error.message };
  }
};

// 파일 삭제
export const deleteStorageFile = async (fileId) => {  // filePath → fileId
  try {
    const response = await fetch(`${API_BASE_URL}/storage/files/${fileId}`, {
      method: 'DELETE'
    });
    return await response.json();
  } catch (error) {
    console.error('파일 삭제 실패:', error);
    return { success: false, error: error.message };
  }
};

// 다중 파일 업로드 (FormData에 files: List[UploadFile])
export const uploadFiles = async (roomId, files) => {
  console.log('uploadFiles start - roomId:', roomId, 'files:', files.length);
  
  try {
    const formData = new FormData();
    formData.append('room_id', roomId);
    files.forEach((file) => formData.append('files', file));

    console.log('FormData ready');

    const response = await fetch(`${API_BASE_URL}/upload/`, {
      method: 'POST',
      body: formData
    });

    console.log('Response received - status:', response.status);

    if (!response.ok) {
      console.log('Response failure - status:', response.status);
      const err = await response.json().catch(() => ({}));
      throw new Error(err.detail || '파일 업로드 실패');
    }

    const jsonData = await response.json();
    console.log('JSON parsed:', jsonData);
    
    // 전역 변수에 저장
    window.__lastUploadResponse = jsonData;
    
    return jsonData;
  } catch (error) {
    console.error('uploadFiles error:', error.message);
    return { success: false, error: error.message };
  }
};

// 계층 회로의 추가 시트 업로드 전용 엔드포인트
export const uploadHierarchicalSheets = async (roomId, files) => {
  try {
    const formData = new FormData();
    files.forEach((file) => formData.append('files', file));

    const response = await fetch(`${API_BASE_URL}/upload/submit-hierarchical/${roomId}`, {
      method: 'POST',
      body: formData
    });

    if (!response.ok) {
      const err = await response.json().catch(() => ({}));
      throw new Error(err.detail || '계층 시트 업로드 실패');
    }

    return await response.json();
  } catch (error) {
    console.error('💥 uploadHierarchicalSheets 에러:', error.message);
    return { success: false, error: error.message };
  }
};

// 🆕 채팅방 분석 결과 저장
export const saveRoomAnalysis = async (roomId, analysisData) => {
  try {
    const response = await fetch(`${API_BASE_URL}/chat/rooms/${roomId}/analysis`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ analysis_data: analysisData })
    });

    if (!response.ok) {
      throw new Error('분석 결과 저장 실패');
    }

    return await response.json();
  } catch (error) {
    console.error('분석 결과 저장 에러:', error);
    return { success: false, error: error.message };
  }
};

// 🆕 채팅방 분석 결과 조회
export const getRoomAnalysis = async (roomId) => {
  try {
    const response = await fetch(`${API_BASE_URL}/chat/rooms/${roomId}/analysis`);

    if (!response.ok) {
      if (response.status === 404) {
        return { success: true, data: null }; // 분석 결과 없음
      }
      throw new Error('분석 결과 조회 실패');
    }

    return await response.json();
  } catch (error) {
    console.error('분석 결과 조회 에러:', error);
    return { success: false, error: error.message };
  }
};