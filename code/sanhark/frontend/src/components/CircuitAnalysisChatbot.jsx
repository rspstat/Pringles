import React, { useState, useEffect } from 'react';
import { MessageSquare, Search, Library, Code, Zap, Menu, Send, Mic, Paperclip, ChevronRight, ChevronDown, FileText } from 'lucide-react';
import './CircuitAnalysisChatbot.css';
import LoginModal from './LoginModal';
import ChatHistory from './ChatHistory';
import { createChatRoom, getChatRooms, sendMessage, getMessages, deleteChatRoom, updateChatRoomName, getRoomFiles } from '../services/api';
import { sendMessageStream } from '../services/api';
import { uploadFile } from '../services/api';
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
                    filePrefix = ` 📎 ${fileNames}`;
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
      displayMessage = `${inputMessage}\n\n📎 ${fileNames}`;
    }

    const userMessage = {
      text: displayMessage,
      sender: 'user'
    };

    setMessages(prev => [...prev, userMessage]);
    setInputMessage('');
    const files = [...uploadedFiles];
    setUploadedFiles([]);

    // 🆕 회로 파일 ID 저장 부분 수정
    const circuitFileIds = files
      .filter(f => f.hasAnalysis)  // 🆕 분석 결과가 있는 파일만
      .map(f => f.id);

    // AI 응답 placeholder
    setMessages(prev => [...prev, {
      text: '',
      sender: 'ai',
      isLoading: true,
      roomId: chatId,
      hasAnalysis: circuitFileIds.length > 0,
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
    // 🆕 이미 파일이 업로드되어 있으면 차단
    if (uploadedFiles.length >= 1) {
      alert('파일을 2개 이상 업로드할 수 없습니다.');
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
        }
      } catch (error) {
        console.error('자동 채팅방 생성 실패:', error);
        alert('채팅방을 생성할 수 없습니다.');
        return;
      }
    }
    
    const input = document.createElement('input');
    input.type = 'file';
    input.accept = '.txt,.pdf,.sch,.brd,.png,.jpg,.jpeg,.kicad_sch,.kicad_pcb';
    input.onchange = async (e) => {
      const file = e.target.files[0];
      if (file && chatId) {
        try {
          const response = await uploadFile(chatId, file);
          if (response.success) {
            const newFile = {
              id: response.data.id,
              name: file.name,
              url: response.data.url,
              hasAnalysis: response.data.analysis?.success || false
            };
            setUploadedFiles(prev => [...prev, newFile]);
          }
        } catch (error) {
          console.error('파일 업로드 실패:', error);
          alert('파일 업로드에 실패했습니다.');
        }
      }
    };
    input.click();
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  };

  const handleSelectChat = async (chatId) => {
      setCurrentChatId(chatId);
      
      try {
        const response = await getMessages(chatId);
        if (response.success) {
          const formattedMessages = response.data.map(msg => {
            let content = msg.content;
            
            if (msg.role === 'user' && content.includes('[첨부된 파일]')) {
              // 사용자 텍스트 추출
              const parts = content.split('[첨부된 파일]');
              const userText = parts[0].trim();
              
              // 파일명만 추출 (중복 방지)
              const fileMatches = content.match(/- (.+?):/g);
              if (fileMatches) {
                // 중복 제거를 위해 Set 사용
                const uniqueFiles = [...new Set(
                  fileMatches.map(match => 
                    match.replace(/^- /, '').replace(/:.*$/, '').trim()
                  )
                )];
                
                const fileNames = uniqueFiles.map(f => `\`${f}\``).join(', ');
                content = userText ? `${userText}\n\n📎 ${fileNames}` : `📎 ${fileNames}`;
              } else {
                content = userText;
              }
            }
            
            return {
              text: content,
              sender: msg.role === 'user' ? 'user' : 'ai',
              roomId: chatId,
              hasAnalysis: msg.role === 'assistant' && msg.attached_file_ids && msg.attached_file_ids.length > 0,
              fileIds: msg.attached_file_ids || []
            };
          });
          setMessages(formattedMessages);
        }
      } catch (error) {
        console.error('메시지 로드 실패:', error);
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
      console.error('채팅방 삭제 실패:', error);
    }
  };

  const handleNewChat = async () => {
    try {
      const response = await createChatRoom('', '');
      
      if (response.success) {
        const newChat = {
          id: response.data.id,
          title: '새 채팅',
          preview: '',
          createdAt: response.data.created_at,
          messages: []
        };
        
        setMessages([]);
        setUploadedFiles([]);
        setCurrentChatId(newChat.id);
        setChatHistory(prev => [newChat, ...prev]);
        setShowChatHistory(true);
      }
    } catch (error) {
      console.error('새 채팅 생성 실패:', error);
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
    
    // 🆕 이미 파일이 업로드되어 있으면 차단
    if (uploadedFiles.length >= 1) {
      alert('파일을 2개 이상 업로드할 수 없습니다.');
      return;
    }
    
    const files = Array.from(e.dataTransfer.files);
    
    // 🆕 여러 파일 드롭 시에도 차단
    if (files.length > 1) {
      alert('파일을 2개 이상 업로드할 수 없습니다.');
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
    
    for (const file of files) {
      try {
        const response = await uploadFile(chatId, file);
        
        if (response.success) {
          setUploadedFiles(prev => [...prev, {
            id: response.data.id,
            name: file.name,
            url: response.data.url,
            hasAnalysis: response.data.analysis?.success || false
          }]);
        }
      } catch (error) {
        console.error('파일 업로드 에러:', file.name, error);
        alert('파일 업로드에 실패했습니다.');
      }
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
      console.log('📊 분석 요청:', message);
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
          console.log('✅ 분석 결과 찾음:', fileWithAnalysis.file_name);
          const analysisResult = typeof fileWithAnalysis.analysis_result === 'string' 
            ? JSON.parse(fileWithAnalysis.analysis_result) 
            : fileWithAnalysis.analysis_result;
          
          setAnalysisData(analysisResult);
          setShowAnalysis(true);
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
              {showChatHistory ? (
                <ChevronDown className="ml-auto" size={16} />
              ) : (
                <ChevronRight className="ml-auto" size={16} />
              )}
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
                        
                        {/* 🆕 분석 리포트 버튼 */}
                        {msg.sender === 'ai' && msg.hasAnalysis && !msg.isLoading && (
                          <button 
                            className="analysis-report-btn"
                            onClick={() => handleShowAnalysis(msg)}  // 🆕 전체 메시지 객체 전달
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