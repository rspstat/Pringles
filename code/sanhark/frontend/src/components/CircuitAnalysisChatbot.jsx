import React, { useState, useEffect } from 'react';
import { MessageSquare, Search, Library, Code, Zap, Menu, Send, Mic, Paperclip, ChevronRight, ChevronDown, FileText, Upload, AlertTriangle } from 'lucide-react';
import './CircuitAnalysisChatbot.css';
import LoginModal from './LoginModal';
import ChatHistory from './ChatHistory';
import { createChatRoom, getChatRooms, sendMessage, getMessages, deleteChatRoom, updateChatRoomName, getRoomFiles, saveRoomAnalysis, getRoomAnalysis } from '../services/api';
import { sendMessageStream } from '../services/api';
import { uploadFile, uploadFiles, uploadHierarchicalSheets } from '../services/api';
import ReactMarkdown from 'react-markdown';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import 'katex/dist/katex.min.css';
import Storage from './Storage';
import AnalysisDashboard from './AnalysisDashboard';

export default function CircuitAnalysisChatbot() {
  const [messages, setMessages] = useState([]);
  const [inputMessage, setInputMessage] = useState('');
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [loginModalOpen, setLoginModalOpen] = useState(false);
  const [currentChatId, setCurrentChatId] = useState(null);
  const [sidebarWidth, setSidebarWidth] = useState(260);
  const [isResizing, setIsResizing] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const [uploadedFiles, setUploadedFiles] = useState([]);
  const [isGenerating, setIsGenerating] = useState(false);
  const textareaRef = React.useRef(null);
  const [storageOpen, setStorageOpen] = useState(false);
  const [analysisData, setAnalysisData] = useState(null);
  const [showAnalysis, setShowAnalysis] = useState(false);
  const [pendingHierarchy, setPendingHierarchy] = useState(null); // 계층 시트 부족 상태 유지
  const [uploadingMissing, setUploadingMissing] = useState(false);

  const [showChatHistory, setShowChatHistory] = useState(() => {
    const saved = localStorage.getItem('showChatHistory');
    return saved !== null ? JSON.parse(saved) : true;
  });
  const [chatHistory, setChatHistory] = useState([]);

  useEffect(() => {
    loadChatRooms();
  }, []);

  const loadChatRooms = async () => {
    try {
      const response = await getChatRooms();
      if (response.success) {
        const formattedChats = await Promise.all(response.data.map(async room => {
          let preview = '';
          try {
            const messagesResponse = await getMessages(room.id);
            if (messagesResponse.success && messagesResponse.data.length > 0) {
              const firstUserMessage = messagesResponse.data.find(msg => msg.role === 'user');
              if (firstUserMessage) {
                let content = firstUserMessage.content;
                
                let filePrefix = '';
                if (content.includes('[첨부된 파일]')) {
                  const fileMatches = content.match(/- (.+?):/g);
                  if (fileMatches) {
                    const fileNames = fileMatches.map(match =>
                      match.replace('- ', '').replace(':', '').trim()
                    ).join(', ');
                    filePrefix = ` ${fileNames}`;
                  }
                  content = content.split('[첨부된 파일]')[0].trim();
                }
                
                preview = content + filePrefix;
              }
            }
          } catch (error) {
            console.error('미리보기 로드 실패:', error);
          }
          
          return {
            id: room.id,
            title: room.name || '새 채팅',
            preview: preview.slice(0, 80) || '채팅을 시작해보세요',
            createdAt: room.created_at,
            messages: []
          };
        }));
        setChatHistory(formattedChats);
      }
    } catch (error) {
      console.error('채팅방 목록 로드 실패:', error);
    }
  };
  
  const handleSendMessage = async () => {
    if (!inputMessage.trim() && uploadedFiles.length === 0) return;
    
    let chatId = currentChatId;
    if (!chatId) {
      try {
        const response = await createChatRoom('', '');
        if (response.success) {
          chatId = response.data.id;
          setCurrentChatId(chatId);
          
          const newChat = {
            id: chatId,
            title: '새 채팅',
            preview: '',
            createdAt: response.data.created_at,
            messages: []
          };
          setChatHistory(prev => [newChat, ...prev]);
          setShowChatHistory(true);
        }
      } catch (error) {
        console.error('자동 채팅방 생성 실패:', error);
        return;
      }
    }

    // 사용자 메시지 구성
    let userMessageContent = inputMessage;
    
    if (uploadedFiles.length > 0) {
      const fileList = uploadedFiles.map(f => `- ${f.name}: ${f.url}`).join('\n');
      userMessageContent += `\n\n[첨부된 파일]\n${fileList}`;
    }

    // 🆕 파일만 있고 메시지 없을 때
    if (uploadedFiles.length > 0) {
      const fileList = uploadedFiles.map(f => `- ${f.name}: ${f.url}`).join('\n');
      if (userMessageContent.trim()) {
        userMessageContent += `\n\n[첨부된 파일]\n${fileList}`;
      } else {
        userMessageContent = `[첨부된 파일]\n${fileList}\n\n이 파일을 분석해주세요.`;  // 🆕 기본 메시지 추가
      }
    }

    // 화면 표시용 메시지
    let displayMessage = inputMessage;
    if (uploadedFiles.length > 0) {
      const fileNames = uploadedFiles.map(f => `\`${f.name}\``).join(', ');
      displayMessage = `${inputMessage}\n\n[파일] ${fileNames}`;
    }

    const userMessage = {
      text: displayMessage,
      sender: 'user'
    };

    setMessages(prev => [...prev, userMessage]);
    setInputMessage('');
    const files = [...uploadedFiles];
    setUploadedFiles([]);

    // 🔧 수정: 회로 파일 ID 저장 부분 수정
    const circuitFileIds = files
      .filter(f => f.hasAnalysis)  // 분석 결과가 있는 파일만
      .map(f => f.id);

    console.log('🔍 파일 분석 체크:', { 
      files, 
      circuitFileIds,
      hasAnalysis: circuitFileIds.length > 0 
    });

    // AI 응답 placeholder
    setMessages(prev => [...prev, {
      text: '',
      sender: 'ai',
      isLoading: true,
      roomId: chatId,
      hasAnalysis: circuitFileIds.length > 0,  // 🔧 분석이 있으면 true
      fileIds: circuitFileIds
    }]);

    setIsGenerating(true);

    try {
      let fullResponse = '';
      
      await sendMessageStream(chatId, userMessageContent, (chunk) => {
        fullResponse += chunk;
        setMessages(prev => {
          const newMessages = [...prev];
          const lastMessage = newMessages[newMessages.length - 1];
          if (lastMessage.sender === 'ai') {
            lastMessage.text = fullResponse;
            lastMessage.isLoading = false;
          }
          return newMessages;
        });
      });

      setIsGenerating(false);
      
      if (messages.length === 0) {
        const newTitle = inputMessage.slice(0, 30) + (inputMessage.length > 30 ? '...' : '');
        await updateChatRoomName(chatId, newTitle);
        loadChatRooms();
      }

    } catch (error) {
      console.error('메시지 전송 실패:', error);
      setMessages(prev => {
        const newMessages = [...prev];
        const lastMessage = newMessages[newMessages.length - 1];
        if (lastMessage.sender === 'ai') {
          lastMessage.text = '오류가 발생했습니다. 다시 시도해주세요.';
          lastMessage.isLoading = false;
        }
        return newMessages;
      });
      setIsGenerating(false);
    }
  };
  
  const handleStopGenerating = () => {
    setIsGenerating(false);
    setMessages(prev => prev.filter(msg => !msg.streaming));
  };

  const handleFileClick = async () => {
    // 🆕 이미 파일이 2개 업로드되어 있으면 차단
    if (uploadedFiles.length >= 2) {
      alert('최대 2개의 파일(.kicad_sch + .kicad_pcb)까지 업로드할 수 있습니다.');
      return;
    }

    let chatId = currentChatId;
    if (!chatId) {
      try {
        const response = await createChatRoom('', '');
        if (response.success) {
          chatId = response.data.id;
          setCurrentChatId(chatId);
          
          const newChat = {
            id: chatId,
            title: '새 채팅',
            preview: '',
            createdAt: response.data.created_at,
            messages: []
          };
          setChatHistory(prev => [newChat, ...prev]);
          setShowChatHistory(true);
        } else {
          alert('채팅방 생성에 실패했습니다.');
          return;
        }
      } catch (error) {
        console.error('자동 채팅방 생성 실패:', error);
        alert('채팅방을 생성할 수 없습니다.');
        return;
      }
    }

    const input = document.createElement('input');
    input.type = 'file';
    input.multiple = true;  // 🆕 다중 선택 허용 (최대 2개)
    input.accept = '.sch,.brd,.kicad_sch,.kicad_pcb,.pdf,.png,.jpg,.jpeg,.svg';
    
    input.onchange = async (e) => {
      const files = Array.from(e.target.files);
      
      // 🆕 업로드 후 총 파일 수가 2개를 초과하면 차단
      if (uploadedFiles.length + files.length > 2) {
        alert('최대 2개의 파일(.kicad_sch + .kicad_pcb)까지 업로드할 수 있습니다.');
        return;
      }
      
      try {
        console.log('📤 업로드 시작:', files.map(f => f.name));
        
        // 🆕 모든 파일을 한 번에 업로드 (SCH + PCB 병합 분석)
        const response = await uploadFiles(chatId, files);
        
        console.log('📥 업로드 응답:', response);
        
        if (response.success) {
          // 🔧 수정: 분석 결과가 있는지 확인
          const hasAnalysis = !!(response.data && response.data.analysis);
          
          console.log('✅ 업로드 성공 - 분석 여부:', hasAnalysis);
          
          // 모든 파일을 uploadedFiles에 추가
          const newFiles = files.map(file => ({
            id: response.data.id,
            name: file.name,
            url: response.data.storage_url || '',
            hasAnalysis: hasAnalysis  // 🔧 분석 결과 여부 명확히 표시
          }));
          
          setUploadedFiles(prev => [...prev, ...newFiles]);
          
          // 분석 결과가 있으면 데이터만 저장
          if (hasAnalysis) {
            console.log('📊 분석 결과 수신:', response.data.analysis);
            
            const analysisResult = response.data.analysis;
            
            // 분석 데이터 저장
            setAnalysisData(analysisResult);
            
            // 계층 구조 상태 업데이트 및 배너 표시 (3초 지연)
            setTimeout(() => {
              updateHierarchyState(analysisResult);
            }, 3000);
          }
        } else {
          alert('파일 업로드에 실패했습니다: ' + (response.error || '알 수 없는 오류'));
        }
      } catch (error) {
        console.error('❌ 파일 업로드 에러:', error);
        alert('파일 업로드에 실패했습니다.');
      }
    };
    
    input.click();
  };

  // 🆕 수정: handleSelectChat - 자동으로 분석 리포트를 띄우지 않고 채팅방만 로드
  const handleSelectChat = async (chatId) => {
    setCurrentChatId(chatId);
    setUploadedFiles([]);
    setPendingHierarchy(null);
    setAnalysisData(null);
    setShowAnalysis(false);  // 🔧 자동으로 분석 뷰를 띄우지 않음
    
    try {
      // 분석 결과 먼저 로드
      const { getRoomAnalysis } = await import('../services/api');
      const analysisResponse = await getRoomAnalysis(chatId);
      const hasRoomAnalysis = analysisResponse.success && analysisResponse.data;
      
      if (hasRoomAnalysis) {
        setAnalysisData(analysisResponse.data);
        updateHierarchyState(analysisResponse.data);
      }
      
      // 메시지 로드
      const response = await getMessages(chatId);
      if (response.success) {
        const formattedMessages = response.data.map(msg => {
          let content = msg.content;
          
          // 🔧 AI 메시지에서 내부 참조용 텍스트 제거
          if (msg.role === 'assistant' && content.includes('[내부 참조용 - 분석 요약]')) {
            // 내부 참조용 부분과 그 이후 실제 사용자에게 보여줄 메시지 분리
            const parts = content.split(/\n\n(?=회로 파일이 성공적으로 분석되었습니다)/);
            if (parts.length > 1) {
              content = parts[parts.length - 1]; // 마지막 부분만 (사용자에게 보여줄 메시지)
            }
          }
          
          if (msg.role === 'user' && content.includes('[첨부된 파일]')) {
            const parts = content.split('[첨부된 파일]');
            const userText = parts[0].trim();
            
            const fileMatches = content.match(/- (.+?):/g);
            if (fileMatches) {
              const uniqueFiles = [...new Set(
                fileMatches.map(match => 
                  match.replace(/^- /, '').replace(/:.*$/, '').trim()
                )
              )];
              
              const fileNames = uniqueFiles.map(f => `\`${f}\``).join(', ');
              content = userText ? `${userText}\n\n[파일] ${fileNames}` : `[파일] ${fileNames}`;
            } else {
              content = userText;
            }
          }
          
          // 🔧 수정: AI 메시지에 hasAnalysis와 fileIds 추가
          const isAIMessage = msg.role === 'assistant';
          const fileIds = msg.attached_file_ids || [];
          
          // 🔧 분석 결과가 있으면 AI 메시지에 표시
          const messageHasAnalysis = isAIMessage && (fileIds.length > 0 || hasRoomAnalysis);
          
          return {
            text: content,
            sender: msg.role === 'user' ? 'user' : 'ai',
            roomId: chatId,
            hasAnalysis: messageHasAnalysis,
            fileIds: fileIds
          };
        });
        setMessages(formattedMessages);
      }
    } catch (error) {
      console.error('메시지/분석 로드 실패:', error);
    }
  };

  const handleDeleteChat = async (chatId) => {
    try {
      await deleteChatRoom(chatId);
      setChatHistory(prev => prev.filter(chat => chat.id !== chatId));
      if (currentChatId === chatId) {
        setCurrentChatId(null);
        setMessages([]);
      }
    } catch (error) {
      console.error('채팅 삭제 실패:', error);
    }
  };

  const handleNewChat = async () => {
    try {
      const response = await createChatRoom('새 채팅', '');
      if (response.success) {
        const chatId = response.data.id;
        setCurrentChatId(chatId);
        
        const newChat = {
          id: chatId,
          title: '새 채팅',
          preview: '',
          createdAt: response.data.created_at,
          messages: []
        };
        
        setChatHistory(prev => [newChat, ...prev]);
        setMessages([]);
        setUploadedFiles([]);
        setPendingHierarchy(null);
        setAnalysisData(null);
        setShowAnalysis(false);
      }
    } catch (error) {
      console.error('새 채팅 생성 실패:', error);
    }
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  };

  const handleDragEnter = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(true);
  };

  const handleDragLeave = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    e.stopPropagation();
  };

  const handleDrop = async (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
    
    // 🆕 이미 파일이 2개 업로드되어 있으면 차단
    if (uploadedFiles.length >= 2) {
      alert('최대 2개의 파일(.kicad_sch + .kicad_pcb)까지 업로드할 수 있습니다.');
      return;
    }
    
    const files = Array.from(e.dataTransfer.files);
    
    // 🆕 업로드 후 총 파일 수가 2개를 초과하면 차단
    if (uploadedFiles.length + files.length > 2) {
      alert('최대 2개의 파일(.kicad_sch + .kicad_pcb)까지 업로드할 수 있습니다.');
      return;
    }
    
    let chatId = currentChatId;
    
    if (!chatId) {
      try {
        const response = await createChatRoom('', '');
        
        if (response.success) {
          chatId = response.data.id;
          
          const newChat = {
            id: chatId,
            title: '새 채팅',
            preview: '',
            createdAt: response.data.created_at,
            messages: []
          };
          
          setChatHistory(prev => [newChat, ...prev]);
          setCurrentChatId(chatId);
          setShowChatHistory(true);
        } else {
          alert('채팅방 생성에 실패했습니다.');
          return;
        }
      } catch (error) {
        console.error('자동 채팅방 생성 실패:', error);
        alert('채팅방을 생성할 수 없습니다.');
        return;
      }
    }
    
    try {
      // 🆕 모든 파일을 한 번에 업로드 (SCH + PCB 병합 분석)
      const response = await uploadFiles(chatId, files);
      
      if (response.success) {
        // 🔧 수정: 분석 결과 확인
        const hasAnalysis = !!(response.data && response.data.analysis);
        
        // 모든 파일을 uploadedFiles에 추가
        const newFiles = files.map(file => ({
          id: response.data.id,
          name: file.name,
          url: response.data.storage_url || '',
          hasAnalysis: hasAnalysis
        }));
        setUploadedFiles(prev => [...prev, ...newFiles]);
        
        // 분석 결과가 있으면 모달 표시
        if (hasAnalysis) {
          console.log('분석 결과 수신:', response.data.analysis);
        }
      }
    } catch (error) {
      console.error('파일 업로드 에러:', error);
      alert('파일 업로드에 실패했습니다.');
    }
  };

  const handleInputChange = (e) => {
    setInputMessage(e.target.value);
    
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = textareaRef.current.scrollHeight + 'px';
    }
  };

  const handleShowAnalysis = async (message) => {
    try {
      console.log('분석 요청:', message);
      const filesResponse = await getRoomFiles(message.roomId || currentChatId);
      
      if (filesResponse.success && filesResponse.data.length > 0) {
        let fileWithAnalysis = null;
        
        // 메시지에 연결된 파일 ID로 찾기
        if (message.fileIds && message.fileIds.length > 0) {
          console.log('파일 ID로 검색:', message.fileIds);
          fileWithAnalysis = filesResponse.data.find(f => 
            message.fileIds.includes(f.id) && f.analysis_result
          );
        }
        
        // 못 찾으면 가장 최근 파일
        if (!fileWithAnalysis) {
          console.log('최근 파일로 대체');
          fileWithAnalysis = filesResponse.data
            .filter(f => f.analysis_result)
            .sort((a, b) => new Date(b.uploaded_at) - new Date(a.uploaded_at))[0];
        }
        
        if (fileWithAnalysis) {
          console.log('분석 결과 찾음 (fileWithAnalysis):', fileWithAnalysis);
          console.log('파일명(name):', fileWithAnalysis.name || fileWithAnalysis.display_name || fileWithAnalysis.file_name);
          let analysisResult = typeof fileWithAnalysis.analysis_result === 'string' 
            ? JSON.parse(fileWithAnalysis.analysis_result) 
            : fileWithAnalysis.analysis_result;
          
          // 중첩된 validation 구조 펼치기
          if (analysisResult.validation && !analysisResult.logical_errors) {
            const validation = analysisResult.validation;
            analysisResult = {
              ...analysisResult,
              logical_errors: validation.logical_errors || {},
              structural_errors: validation.structural_errors || {},
              errors: validation.errors || [],
              warnings: validation.warnings || [],
              info: validation.info || [],
              summary: analysisResult.summary || validation.summary || {}
            };
          }
          
          // parsed_data에 통계/ BOM/ 그래프/품질점수가 있는 경우 top-level로 올리기
          try {
            const pd = analysisResult.parsed_data || {};
            if (!analysisResult.statistics && pd.statistics) {
              analysisResult.statistics = pd.statistics;
            }
            if (!analysisResult.bom && pd.bom) {
              analysisResult.bom = pd.bom;
            }
            if (!analysisResult.graph_analysis && pd.graph_analysis) {
              analysisResult.graph_analysis = pd.graph_analysis;
            }
            if (!analysisResult.quality_score && analysisResult.quality_score == null && pd.quality_score) {
              analysisResult.quality_score = pd.quality_score;
            }
          } catch (e) {
            console.warn('정규화 중 parsed_data lifting 실패:', e);
          }
          console.log('정규화된 분석 결과:', analysisResult);
          setAnalysisData(analysisResult);
          setShowAnalysis(true);
          updateHierarchyState(analysisResult);
          // 🆕 분석 결과 저장
          try {
            if (currentChatId) {
              await saveRoomAnalysis(currentChatId, analysisResult);
            }
          } catch (err) {
            console.warn('분석 결과 저장 실패:', err);
          }
        } else {
          alert('분석 결과를 찾을 수 없습니다.');
        }
      }
    } catch (error) {
      console.error('분석 결과 로드 실패:', error);
      alert('분석 결과를 불러올 수 없습니다.');
    }
  };

  const startResizing = React.useCallback(() => {
    setIsResizing(true);
  }, []);

  // 계층 시트 부족 상태를 배너에서 유지
  const updateHierarchyState = React.useCallback((analysis) => {
    const hw = analysis?.hierarchical_warning;
    const status = hw?.status || {};

    if (status?.missing_files && status.missing_files.length > 0) {
      setPendingHierarchy({
        message: hw?.message || '추가 시트가 필요합니다.',
        missing_files: status.missing_files,
        required_sheets: hw?.required_sheets || status.required_files || [],
        note: hw?.note || '부족한 시트를 올리면 다시 통합 분석합니다.'
      });
      return;
    }

    if (status?.ready_for_merge) {
      setPendingHierarchy(null);
    }
  }, []);

  // 부족한 계층 시트 업로드 버튼 핸들러 (모달 닫힌 뒤에도 접근 가능)
  const handleUploadMissingSheets = () => {
    if (!currentChatId) {
      alert('채팅방이 없습니다. 먼저 파일을 업로드해 주세요.');
      return;
    }

    const input = document.createElement('input');
    input.type = 'file';
    input.accept = '.kicad_sch,.sch';
    input.multiple = true;

    input.onchange = async (e) => {
      const files = Array.from(e.target.files || []);
      if (files.length === 0) return;

      console.log('[DEBUG] 추가 시트 업로드 시작:', files.map(f => f.name));
      setUploadingMissing(true);
      
      // 사용자 메시지 추가 (업로드한 파일 표시)
      const fileNames = files.map(f => `\`${f.name}\``).join(', ');
      setMessages(prev => [...prev, {
        text: `[파일] ${fileNames}`,
        sender: 'user'
      }]);
      
      // 업로드 중 메시지 표시
      const uploadingMsg = {
        text: `${files.length}개의 파일을 업로드하고 분석 중입니다...`,
        sender: 'ai',
        isLoading: true
      };
      setMessages(prev => [...prev, uploadingMsg]);
      
      try {
        const res = await uploadHierarchicalSheets(currentChatId, files);
        console.log('[DEBUG] uploadHierarchicalSheets 응답:', res);
        
        // 로딩 메시지 제거
        setMessages(prev => prev.filter(msg => msg !== uploadingMsg));
        
        if (!res || !res.success) {
          console.error('[DEBUG] 업로드 실패:', res);
          alert(res?.message || res?.error || '추가 시트 업로드에 실패했습니다.');
          return;
        }

        // 병합 분석이 완료되면 즉시 데이터 업데이트
        if (res.analysis) {
          console.log('[DEBUG] 분석 결과 수신:', res.analysis);
          
          // 분석 데이터 즉시 업데이트 (기존 데이터 교체)
          setAnalysisData(res.analysis);
          updateHierarchyState(res.analysis);
          
          // DB에 저장
          try {
            await saveRoomAnalysis(currentChatId, res.analysis);
          } catch (err) {
            console.warn('분석 결과 저장 실패:', err);
          }
          
          // 1단계: 병합 완료 메시지만 먼저 추가
          setMessages(prev => [...prev, {
            text: '추가 시트를 성공적으로 병합했습니다. 병합된 파일을 분석하고 있습니다...',
            sender: 'ai',
            roomId: currentChatId,
            hasAnalysis: false,
            fileIds: []
          }]);
          
          // 2단계: 1.5초 후 분석 리포트 버튼이 있는 메시지로 교체
          setTimeout(() => {
            setMessages(prev => {
              const newMessages = [...prev];
              const lastMsg = newMessages[newMessages.length - 1];
              if (lastMsg && lastMsg.sender === 'ai' && lastMsg.text.includes('병합했습니다')) {
                lastMsg.text = '추가 시트를 성공적으로 병합했습니다. 병합된 파일 기반 분석 리포트를 확인하세요.';
                lastMsg.hasAnalysis = true;
              }
              return newMessages;
            });
          }, 1500);
          
          console.log('[DEBUG] 병합 분석 완료 - analysisData 업데이트됨');
        } else if (res.missing_files) {
          console.log('[DEBUG] 아직 부족한 파일:', res.missing_files);
          setPendingHierarchy((prev) => ({
            ...(prev || {}),
            missing_files: res.missing_files,
            message: res.message || (prev && prev.message) || '추가 시트가 더 필요합니다.',
          }));
          
          setMessages(prev => [...prev, {
            text: `아직 부족한 파일이 있습니다: ${res.missing_files.join(', ')}`,
            sender: 'ai'
          }]);
        } else {
          console.log('[DEBUG] 기본 성공 응답');
          setMessages(prev => [...prev, {
            text: res.message || '추가 시트를 업로드했습니다.',
            sender: 'ai'
          }]);
        }
      } catch (error) {
        console.error('[DEBUG] 추가 시트 업로드 실패:', error);
        
        // 로딩 메시지 제거
        setMessages(prev => prev.filter(msg => msg !== uploadingMsg));
        
        setMessages(prev => [...prev, {
          text: '추가 시트 업로드 중 오류가 발생했습니다.',
          sender: 'ai'
        }]);
      } finally {
        setUploadingMissing(false);
      }
    };

    input.click();
  };

  const stopResizing = React.useCallback(() => {
    setIsResizing(false);
  }, []);

  const resize = React.useCallback(
    (mouseMoveEvent) => {
      if (isResizing) {
        const newWidth = mouseMoveEvent.clientX;
        if (newWidth >= 200 && newWidth <= 500) {
          setSidebarWidth(newWidth);
        }
      }
    },
    [isResizing]
  );

  React.useEffect(() => {
    window.addEventListener('mousemove', resize);
    window.addEventListener('mouseup', stopResizing);
    return () => {
      window.removeEventListener('mousemove', resize);
      window.removeEventListener('mouseup', stopResizing);
    };
  }, [resize, stopResizing]);

  return (
    <div className={`chatbot-container ${isResizing ? 'resizing' : ''}`}>
      <div 
        className={`sidebar ${sidebarOpen ? 'open' : 'closed'}`}
        style={{ width: sidebarOpen ? `${sidebarWidth}px` : '0' }}
      >
        <div className="sidebar-header">
          <div className="logo">
            <Zap className="logo-icon" />
            <span className="logo-text">Circuit AI</span>
          </div>
        </div>
        
        <div className="sidebar-menu">
          <button className="menu-item" onClick={handleNewChat}>
            <MessageSquare className="menu-icon" />
            <span>새 채팅</span>
          </button>
          
          <button className="menu-item">
            <Search className="menu-icon" />
            <span>채팅 검색</span>
          </button>

          <button className="menu-item">
            <Code className="menu-icon" />
            <span>Code</span>
          </button>
          
          <button className="menu-item" onClick={() => setStorageOpen(true)}>
            <Library className="menu-icon" />
            <span>저장소</span>
          </button>
          
          <button className="menu-item">
            <Zap className="menu-icon" />
            <span>프로젝트</span>
          </button>
          
          <div className="menu-divider">
            <button 
              className="menu-item-small hca-button"
              onClick={() => setShowChatHistory(!showChatHistory)}
            >
              <span>HCA</span>
              {showChatHistory ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
            </button>
            
            {showChatHistory && (
              <div className="chat-history-container">
                <ChatHistory
                  chats={chatHistory}
                  onSelectChat={handleSelectChat}
                  onDeleteChat={handleDeleteChat}
                  currentChatId={currentChatId}
                />
              </div>
            )}
          </div>
        </div>
        
        <div className="sidebar-footer">
          <div 
            className="user-profile"
            onClick={() => setLoginModalOpen(true)}
          >
            <div className="user-avatar">HG</div>
            <div className="user-info">
              <div className="user-name">Hong gildong</div>
              <div className="user-plan">Plus</div>
            </div>
          </div>
        </div>
      </div>

      {sidebarOpen && (
        <div
          className="sidebar-resizer"
          onMouseDown={startResizing}
        />
      )}

      <div className="main-content">
        <div className="header">
          <div className="header-left">
            <button 
              onClick={() => setSidebarOpen(!sidebarOpen)}
              className="header-button"
            >
              <Menu size={20} />
            </button>
            <button className="header-button">
              <MessageSquare size={20} />
            </button>
            <div className="header-title">
              <span className="title-text">Circuit AI</span>
              <span className="title-version">1.0</span>
              <svg className="dropdown-icon" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
              </svg>
            </div>
          </div>
          <button className="header-button">
            <svg width="20" height="20" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 5v.01M12 12v.01M12 19v.01M12 6a1 1 0 110-2 1 1 0 010 2zm0 7a1 1 0 110-2 1 1 0 010 2zm0 7a1 1 0 110-2 1 1 0 010 2z" />
            </svg>
          </button>
        </div>

        {/* 계층 시트 부족 배너 */}
        {pendingHierarchy?.missing_files?.length > 0 && (
          <div className="hierarchy-upload-banner">
            <div className="hierarchy-banner-text">
              <div className="hierarchy-banner-title">
                <AlertTriangle size={18} />
                <span>계층 회로 추가 시트가 필요합니다.</span>
              </div>
              <p className="hierarchy-banner-message">{pendingHierarchy.message}</p>
              <div className="hierarchy-missing-list">
                {pendingHierarchy.missing_files.map((file) => (
                  <span key={file} className="missing-chip">{file}</span>
                ))}
              </div>
            </div>
          </div>
        )}

        <div className="chat-area">
          {messages.length === 0 ? (
            <div className="empty-state">
              <h1 className="welcome-text">도움이 필요하신가요?</h1>
            </div>
          ) : (
            <div className="messages-container">
              {messages.map((msg, idx) => (
                <div key={idx} className={`message ${msg.sender}`}>
                  <div className="message-bubble">
                    {msg.isLoading ? (
                      <span className="loading-dots">
                        <Zap className="loading-icon" size={24} />
                      </span>
                    ) : (
                      <>
                        <ReactMarkdown
                          remarkPlugins={[remarkMath]}
                          rehypePlugins={[rehypeKatex]}
                        >
                          {msg.text}
                        </ReactMarkdown>
                        
                        {/* 🔧 수정: 분석 리포트 버튼 조건 강화 */}
                        {msg.sender === 'ai' && msg.hasAnalysis && !msg.isLoading && (
                          <button 
                            className="analysis-report-btn"
                            onClick={() => handleShowAnalysis(msg)}
                          >
                            <FileText size={16} />
                            <span>분석 리포트 확인</span>
                          </button>
                        )}
                      </>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="input-area">
          <div className="input-wrapper">
            {uploadedFiles.length > 0 && (
              <div className="uploaded-files-preview">
                {uploadedFiles.map((file, idx) => (
                  <div key={idx} className="file-chip">
                    <Paperclip size={14} />
                    <span>{file.name}</span>
                    <button 
                      onClick={() => setUploadedFiles(prev => prev.filter((_, i) => i !== idx))}
                      className="remove-file"
                    >
                      ×
                    </button>
                  </div>
                ))}
              </div>
            )}
            
            <div className="input-container">
              <button 
                className="input-button left"
                onClick={handleFileClick}
                title="파일 첨부"
              >
                <Paperclip size={20} />
              </button>
              
              <textarea
                ref={textareaRef}
                value={inputMessage}
                onChange={handleInputChange}
                onKeyPress={handleKeyPress}
                placeholder="Circuit AI에게 무엇이든 물어보세요"
                className="text-input"
                onDragEnter={handleDragEnter}
                onDragLeave={handleDragLeave}
                onDragOver={handleDragOver}
                onDrop={handleDrop}
                rows="1"
                style={{ resize: 'none', overflow: 'hidden' }}
              />
              
              <div className="input-actions">
                <button className="input-button">
                  <Mic size={20} />
                </button>
                {isGenerating ? (
                  <button 
                    className="input-button stop-generating"
                    onClick={handleStopGenerating}
                    title="답변 중지"
                  >
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
                      <rect x="6" y="6" width="12" height="12" rx="2"></rect>
                    </svg>
                  </button>
                ) : (inputMessage.trim() || uploadedFiles.length > 0) ? (  // 🆕 수정
                  <button 
                    onClick={handleSendMessage}
                    className="send-button"
                  >
                    <Send size={20} />
                  </button>
                ) : null}
              </div>
            </div>
          </div>
        </div>
      </div>

      <LoginModal 
        isOpen={loginModalOpen} 
        onClose={() => setLoginModalOpen(false)} 
      />

      {storageOpen && (
        <Storage 
          onSelectChat={handleSelectChat}
          onClose={() => setStorageOpen(false)}
          onShowAnalysis={(analysisData) => {
            setAnalysisData(analysisData);
            setShowAnalysis(true);
          }}
        />
      )}

      {showAnalysis && analysisData && (
        <AnalysisDashboard 
          analysisData={analysisData}
          onClose={() => setShowAnalysis(false)}
        />
      )}
    </div>
  );
}