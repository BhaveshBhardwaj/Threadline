import {
  AlertCircle,
  ArrowRight,
  Bot,
  Calendar,
  Check,
  ChevronDown,
  ChevronRight,
  Code,
  Copy,
  Database,
  Flame,
  Folder,
  Globe,
  History,
  Layers,
  Link2,
  Maximize2,
  MessageSquare,
  Mic,
  MicOff,
  Minimize2,
  Radio,
  RotateCcw,
  Search,
  Send,
  Sparkles,
  Square,
  Terminal,
  User,
  Volume2,
  VolumeX,
  X,
  Zap,
} from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { api, post } from '../api';
import './LiveAssistant.css';

const WELCOME_MESSAGE = {
  role: 'assistant',
  content: "Hello! I'm Threadline. I can capture commitments, review local memory, and prepare workflows. What would you like to do?",
  model: 'Threadline Local Assistant',
};

export function LiveAssistant({ isOpen, onClose, setToast, onMemoryChange, onOpenLab }) {
  const [messages, setMessages] = useState([WELCOME_MESSAGE]);
  const [sessionId, setSessionId] = useState(() => { try { return localStorage.getItem('threadline.live.sessionId'); } catch { return null; } });
  const sessionRef = useRef(sessionId);
  const [sessions, setSessions] = useState([]);
  const [showHistory, setShowHistory] = useState(false);
  const [restoringChat, setRestoringChat] = useState(false);
  const [input, setInput] = useState('');
  const [isListening, setIsListening] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [isThinking, setIsThinking] = useState(false);
  const [voiceEnabled, setVoiceEnabled] = useState(true);
  const [continuousCapture, setContinuousCapture] = useState(false);
  const [copiedId, setCopiedId] = useState(null);
  const [workflowConsents, setWorkflowConsents] = useState({});
  const [workflowBusyId, setWorkflowBusyId] = useState(null);
  const [externalApprovals, setExternalApprovals] = useState({});
  const [externalBusyIndex, setExternalBusyIndex] = useState(null);
  const [showConnectors, setShowConnectors] = useState(false);
  const [showAgentMenu, setShowAgentMenu] = useState(false);
  const [connectors, setConnectors] = useState([]);
  const [allTools, setAllTools] = useState([]);
  const [selectedToolName, setSelectedToolName] = useState('');
  const [selectedToolConnectorId, setSelectedToolConnectorId] = useState(null);
  const [toolArgsText, setToolArgsText] = useState('{}');
  const [toolConsent, setToolConsent] = useState(false);
  const [toolBusy, setToolBusy] = useState(false);
  const [suggestions, setSuggestions] = useState([
    'When is my next walk?',
    'Show my open commitments',
    'Remember I go for a walk every morning',
    'What have I saved?',
    'Create a workflow for a weekly review',
    'Is this message a scam?',
  ]);

  const recognitionRef = useRef(null);
  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    if (isOpen) {
      api('/connectors/').then(setConnectors).catch(() => []);
      api('/connectors/all_tools').then((d) => {
        const tools = d.tools || [];
        setAllTools(tools);
        setSelectedToolName(current => current || tools.find(tool => tool.category === 'built_in')?.name || tools[0]?.name || '');
      }).catch(() => []);
      let cancelled = false;
      const restore = async () => {
        setRestoringChat(true);
        try {
          let available = await api('/live/sessions');
          let activeId = sessionRef.current;
          if (!activeId || !available.some(item => item.id === activeId)) activeId = available[0]?.id;
          if (!activeId) {
            const created = await post('/live/sessions');
            activeId = created.session_id;
            available = [created, ...available];
          }
          const thread = await api(`/live/sessions/${activeId}`);
          if (cancelled) return;
          sessionRef.current = activeId;
          setSessionId(activeId);
          try { localStorage.setItem('threadline.live.sessionId', activeId); } catch {}
          setSessions(available);
          setMessages(thread.messages.length ? thread.messages : [WELCOME_MESSAGE]);
        } catch (error) {
          if (!cancelled) setToast(`Couldn't restore chat history: ${error.message}`);
        } finally {
          if (!cancelled) setRestoringChat(false);
        }
      };
      restore();
      return () => { cancelled = true; };
    }
  }, [isOpen]);

  const activateSession = async (id) => {
    try {
      const thread = await api(`/live/sessions/${id}`);
      sessionRef.current = id;
      setSessionId(id);
      try { localStorage.setItem('threadline.live.sessionId', id); } catch {}
      setMessages(thread.messages.length ? thread.messages : [WELCOME_MESSAGE]);
      setShowHistory(false);
    } catch (error) { setToast(`Couldn't open conversation: ${error.message}`); }
  };

  const startNewConversation = async () => {
    try {
      const created = await post('/live/sessions');
      sessionRef.current = created.session_id;
      setSessionId(created.session_id);
      try { localStorage.setItem('threadline.live.sessionId', created.session_id); } catch {}
      setSessions(current => [created, ...current]);
      setMessages([WELCOME_MESSAGE]);
      setShowHistory(false);
    } catch (error) { setToast(`Couldn't start a new conversation: ${error.message}`); }
  };

  // Auto-scroll chat feed
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isThinking]);

  // Speech Recognition setup (Web Speech API)
  useEffect(() => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SpeechRecognition) {
      const recognition = new SpeechRecognition();
      recognition.continuous = false;
      recognition.interimResults = false;
      recognition.lang = 'en-US';

      recognition.onstart = () => {
        setIsListening(true);
      };

      recognition.onresult = (event) => {
        const transcript = event.results[0][0].transcript;
        if (transcript.trim()) {
          handleSendMessage(transcript.trim());
        }
      };

      recognition.onerror = (event) => {
        console.warn('Speech recognition error:', event.error);
        setIsListening(false);
      };

      recognition.onend = () => {
        setIsListening(false);
      };

      recognitionRef.current = recognition;
    }
  }, []);

  // Text to Speech playback
  const speakText = useCallback(
    (text) => {
      if (!voiceEnabled || !window.speechSynthesis) return;
      window.speechSynthesis.cancel(); // Stop any pending speech
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.rate = 1.05;
      utterance.pitch = 1.0;

      utterance.onstart = () => setIsSpeaking(true);
      utterance.onend = () => {
        setIsSpeaking(false);
        // In continuous capture mode, resume listening after speaking
        if (continuousCapture && recognitionRef.current) {
          try {
            recognitionRef.current.start();
          } catch (e) {
            // Already started
          }
        }
      };
      utterance.onerror = () => setIsSpeaking(false);

      window.speechSynthesis.speak(utterance);
    },
    [voiceEnabled, continuousCapture]
  );

  // Toggle voice recognition
  const toggleListening = () => {
    if (!recognitionRef.current) {
      setToast('Microphone speech recognition is not supported in this browser. You can type in the chat box.');
      return;
    }

    if (isListening) {
      recognitionRef.current.stop();
      setIsListening(false);
    } else {
      window.speechSynthesis?.cancel();
      setIsSpeaking(false);
      try {
        recognitionRef.current.start();
      } catch (e) {
        console.warn('Error starting speech recognition:', e);
      }
    }
  };

  // Toggle the browser's speech-recognition loop; this is not Gemini Live.
  const toggleContinuousCapture = () => {
    const nextState = !continuousCapture;
    setContinuousCapture(nextState);
    if (nextState) {
      setToast('Microphone capture is on. Browser speech recognition sends each transcript to Threadline.');
      if (!isListening && recognitionRef.current) {
        try {
          recognitionRef.current.start();
        } catch (e) {}
      }
    } else {
      if (isListening && recognitionRef.current) {
        recognitionRef.current.stop();
      }
      setToast('Continuous Capture paused.');
    }
  };

  // Send message to live assistant
  const handleSendMessage = async (textToSend) => {
    const content = textToSend || input;
    if (!content.trim() || restoringChat) return;

    const userMsg = { role: 'user', content: content.trim() };
    setMessages((prev) => [...prev, userMsg]);
    setInput('');
    setIsThinking(true);
    const requestId = globalThis.crypto?.randomUUID?.() || `chat-${Date.now()}-${Math.random().toString(16).slice(2)}`;

    try {
      let activeSessionId = sessionRef.current;
      if (!activeSessionId) {
        const created = await post('/live/sessions');
        activeSessionId = created.session_id;
        sessionRef.current = activeSessionId;
        setSessionId(activeSessionId);
        try { localStorage.setItem('threadline.live.sessionId', activeSessionId); } catch {}
      }
      const historyPayload = messages.slice(-6).map((m) => ({ role: m.role, content: m.content }));
      const res = await post('/live/chat', {
        message: content.trim(),
        history: historyPayload,
        continuous_mode: continuousCapture,
        request_id: requestId,
        session_id: activeSessionId,
      });

      const assistantMsg = {
        role: 'assistant',
        content: res.reply,
        voice_summary: res.voice_summary,
        action_executed: res.action_executed,
        model: res.model_used,
      };

      setMessages((prev) => [...prev, assistantMsg]);
      if (res.session_id) sessionRef.current = res.session_id;
      api('/live/sessions').then(setSessions).catch(() => {});
      if (['loop_created', 'loop_updated', 'loop_deleted'].includes(res.action_executed?.type)) onMemoryChange?.();
      if (res.suggestions?.length > 0) {
        setSuggestions(res.suggestions);
      }

      // Voice response
      if (res.voice_summary) {
        speakText(res.voice_summary);
      }
    } catch (e) {
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: `I ran into an issue processing that: ${e.message}. Please try again.`,
          model: 'System Error',
        },
      ]);
    } finally {
      setIsThinking(false);
    }
  };

  const confirmChatWorkflow = async (previewId, messageIndex) => {
    if (!workflowConsents[previewId]) return;
    setWorkflowBusyId(previewId);
    try {
      const result = await post('/workflows/compile/confirm', { preview_id: previewId, confirmed: true });
      setMessages(current => current.map((message, index) => index === messageIndex
        ? {
            ...message,
            content: result.compiled
              ? `Workflow “${result.workflow.name}” was compiled and saved as a reusable skill. Review and approve its run separately before it performs local writes.`
              : (result.message || 'The workflow did not pass validation.'),
            action_executed: { ...message.action_executed, result, completed: true },
          }
        : message));
    } catch (error) {
      setMessages(current => current.map((message, index) => index === messageIndex
        ? { ...message, content: `Workflow compilation failed: ${error.message}` }
        : message));
    } finally {
      setWorkflowBusyId(null);
      setWorkflowConsents(current => ({ ...current, [previewId]: false }));
    }
  };

  const confirmExternalTool = async (tool, messageIndex) => {
    if (!externalApprovals[messageIndex]) return;
    setExternalBusyIndex(messageIndex);
    try {
      const result = await post('/connectors/call_tool', {
        tool_name: tool.tool_name,
        connector_id: tool.connector_id,
        args: tool.args || {},
        source_caller: 'live_assistant',
        confirmed: true,
      });
      setMessages(current => current.map((message, index) => index === messageIndex
        ? { ...message, content: result.success === false ? 'The connected MCP server reported an error.' : `Completed ${tool.tool_name} through ${result.connector_name}.`, action_executed: { ...message.action_executed, output: result, approval_completed: true } }
        : message));
    } catch (error) {
      setMessages(current => current.map((message, index) => index === messageIndex
        ? { ...message, content: `External tool call failed: ${error.message}`, action_executed: { ...message.action_executed, approval_completed: true } }
        : message));
    } finally {
      setExternalBusyIndex(null);
      setExternalApprovals(current => ({ ...current, [messageIndex]: false }));
    }
  };

  const runSelectedTool = async () => {
    const tool = allTools.find(item => item.name === selectedToolName && (item.connector_id || null) === selectedToolConnectorId);
    if (!tool || !toolConsent || toolBusy) return;
    let args;
    try { args = JSON.parse(toolArgsText || '{}'); }
    catch { setToast('Tool arguments must be valid JSON.'); return; }
    if (!args || typeof args !== 'object' || Array.isArray(args)) { setToast('Tool arguments must be a JSON object.'); return; }
    setToolBusy(true);
    try {
      const result = await post('/connectors/call_tool', {
        tool_name: tool.name,
        connector_id: selectedToolConnectorId || null,
        args,
        source_caller: 'live_assistant',
        confirmed: true,
      });
      const summary = result.success === false
        ? `Tool ${tool.name} returned an error.`
        : `Ran ${tool.name} ${tool.category === 'mcp_connector' ? `through ${tool.connector_name}` : 'locally'}.`;
      setMessages(current => [...current, { role: 'assistant', content: summary, model: 'Threadline Tool Runtime', action_executed: { type: 'tool_executed', tool_name: tool.name, connector: tool.connector_name, output: result } }]);
      if (tool.name.startsWith('memory.') || tool.side_effects !== 'read') onMemoryChange?.();
      setToolConsent(false);
    } catch (error) {
      setMessages(current => [...current, { role: 'assistant', content: `Tool call was not completed: ${error.message}`, model: 'Threadline Tool Runtime' }]);
    } finally { setToolBusy(false); }
  };

  const openAgentLab = (tab) => {
    setShowAgentMenu(false);
    onOpenLab?.(tab);
  };

  const copyToClipboard = (text, id) => {
    navigator.clipboard?.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  if (!isOpen) return null;

  return (
    <div className="live-modal-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="live-container">
        {/* Header */}
        <header className="live-header">
          <div className="live-header-brand">
            <div className="live-logo-orb">
              <Sparkles size={16} />
            </div>
            <div>
              <h3>Sovereign Live Assistant</h3>
              <span>Local Threadline chat · Nemotron for confirmed workflows</span>
            </div>
          </div>
          <div className="live-header-actions">
            <button className={`live-icon-btn ${showAgentMenu ? 'active' : ''}`} title="Agent Lab modules" onClick={() => setShowAgentMenu(value => !value)}>
              <Layers size={15} />
              <ChevronDown size={10} />
            </button>
            <button
              className={`live-icon-btn ${showConnectors ? 'active' : ''}`}
              title={showConnectors ? 'Hide available tools' : 'Browse and run local and connected tools'}
              onClick={() => setShowConnectors(!showConnectors)}
            >
              <Link2 size={15} />
            </button>
            <button
              className={`live-icon-btn ${voiceEnabled ? 'active' : ''}`}
              title={voiceEnabled ? 'Mute AI voice output' : 'Enable AI voice output'}
              onClick={() => {
                const next = !voiceEnabled;
                setVoiceEnabled(next);
                if (!next) window.speechSynthesis?.cancel();
              }}
            >
              {voiceEnabled ? <Volume2 size={15} /> : <VolumeX size={15} />}
            </button>
            <button
              className={`live-icon-btn ${continuousCapture ? 'active' : ''}`}
              title={continuousCapture ? 'Stop browser microphone capture' : 'Start browser microphone capture'}
              onClick={toggleContinuousCapture}
            >
              <Radio size={15} />
            </button>
            <button
              className={`live-icon-btn ${showHistory ? 'active' : ''}`}
              title="Conversation history"
              onClick={() => { api('/live/sessions').then(setSessions).catch(() => {}); setShowHistory(value => !value); }}
            >
              <History size={15} />
            </button>
            <button className="live-icon-btn" title="Start a new conversation; previous chats are kept" onClick={startNewConversation}><RotateCcw size={15} /></button>
            <button className="live-icon-btn" title="Close" onClick={onClose}>
              <X size={17} />
            </button>
          </div>
        </header>

        {showAgentMenu && (
          <div className="live-agent-menu">
            <strong>AGENT LAB</strong>
            {[
              ['Capture a new skill', 'apprenticeship'],
              ['Workflows and simulations', 'workflows'],
              ['Connected tools and MCP', 'connectors'],
              ['Computer-use agent', 'device'],
              ['Earned autonomy and policies', 'conformal'],
              ['Preferences and review questions', 'preferences'],
              ['Tool synthesizer', 'synthesizer'],
              ['World model and experiments', 'world_model'],
              ['Dreams, proofs, and audits', 'dreams'],
            ].map(([label, tab]) => (
              <button key={tab} onClick={() => openAgentLab(tab)}><span>{label}</span><ArrowRight size={12} /></button>
            ))}
          </div>
        )}

        {showHistory && (
          <div className="chat-history-popover">
            <div className="chat-history-title">Saved conversations</div>
            {sessions.length ? sessions.map(item => (
              <button key={item.id} className={`chat-history-item ${item.id === sessionId ? 'current' : ''}`} onClick={() => activateSession(item.id)}>
                <span>{item.title || 'New conversation'}</span>
                <small>{new Date(item.updated_at).toLocaleString()}</small>
              </button>
            )) : <div className="chat-history-empty">No saved conversations yet.</div>}
          </div>
        )}

        {/* Connected Tools & MCP Tray */}
        {showConnectors && (
          <div style={{ padding: '12px 18px', background: '#101712', borderBottom: '1px solid #1f2c22' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 8 }}>
              <span style={{ font: '600 8px var(--mono)', color: '#88a88e', letterSpacing: '0.6px' }}>
                VERIFIED MCP TOOLS ({allTools.filter(t => t.category === 'mcp_connector' && t.enabled).length})
              </span>
              <span style={{ fontSize: 8, color: '#68826c' }}>
                {allTools.filter(t => t.category === 'built_in' && t.enabled).length} LOCAL TOOLS · {connectors.filter(c => c.status === 'connected' && c.enabled).length} EXTERNAL CONNECTORS ACTIVE
              </span>
            </div>
            {connectors.filter(c => c.status === 'connected' && c.enabled).length === 0 && (
              <div style={{ marginBottom: 8, color: '#91a693', fontSize: 9, lineHeight: 1.5 }}>
                No external MCP server has completed a handshake yet. Threadline's built-in local tools still work; configure a real server in Delegate &gt; Connectors to add external apps. Example connector cards are not live integrations.
              </div>
            )}
            <div className="live-tool-runner">
              <label htmlFor="live-tool-select">SELECT A VERIFIED LOCAL OR MCP TOOL</label>
              <select id="live-tool-select" value={selectedToolConnectorId ? `${selectedToolConnectorId}::${selectedToolName}` : selectedToolName} onChange={event => { const [connectorId, ...nameParts] = event.target.value.includes('::') ? event.target.value.split('::') : ['', event.target.value]; setSelectedToolConnectorId(connectorId || null); setSelectedToolName(nameParts.join('::')); setToolConsent(false); }}>
                <optgroup label="Built-in Threadline tools">{allTools.filter(tool => tool.category === 'built_in' && tool.enabled).map(tool => <option key={tool.name} value={tool.name}>{tool.name}</option>)}</optgroup>
                {allTools.some(tool => tool.category === 'mcp_connector' && tool.enabled) && <optgroup label="Handshaken MCP tools">{allTools.filter(tool => tool.category === 'mcp_connector' && tool.enabled).map(tool => <option key={`${tool.connector_id}:${tool.name}`} value={`${tool.connector_id}::${tool.name}`}>{tool.name} · {tool.connector_name}</option>)}</optgroup>}
              </select>
              {allTools.find(tool => tool.name === selectedToolName && (tool.connector_id || null) === selectedToolConnectorId) && <small>{allTools.find(tool => tool.name === selectedToolName && (tool.connector_id || null) === selectedToolConnectorId).description} · {allTools.find(tool => tool.name === selectedToolName && (tool.connector_id || null) === selectedToolConnectorId).side_effects} · {allTools.find(tool => tool.name === selectedToolName && (tool.connector_id || null) === selectedToolConnectorId).risk} risk</small>}
              <textarea aria-label="Tool arguments JSON" value={toolArgsText} onChange={event => setToolArgsText(event.target.value)} rows={3} spellCheck="false" />
              <label className="live-tool-consent"><input type="checkbox" checked={toolConsent} onChange={event => setToolConsent(event.target.checked)} />I reviewed the tool and arguments. I approve this run and any MCP data disclosure.</label>
              <button className="button button-primary" disabled={!selectedToolName || !toolConsent || toolBusy} onClick={runSelectedTool}>{toolBusy ? 'Running…' : 'Verify and run tool'}</button>
            </div>
          </div>
        )}

        {/* Gemini Live Visualizer Orb */}
        <section className="live-visualizer-section">
          <div
            className={`live-orb-wrapper ${
              isListening ? 'is-listening' : isSpeaking ? 'is-speaking' : isThinking ? 'is-thinking' : ''
            }`}
            onClick={toggleListening}
            title={isListening ? 'Listening... click to pause' : 'Click to speak'}
          >
            <div className="live-orb-aura" />
            <div className="live-orb-core">
              {isListening ? (
                <Mic size={34} />
              ) : isSpeaking ? (
                <Volume2 size={34} />
              ) : isThinking ? (
                <Sparkles size={34} className="spin" />
              ) : (
                <Bot size={34} />
              )}
            </div>
          </div>

          <div className={`live-status-pill ${isListening ? 'recording' : ''}`}>
            {isListening ? (
              <>
                <span className="live-trigger-dot" style={{ background: '#ff7c6b' }} />
                <span>LISTENING... SPEAK FREELY</span>
              </>
            ) : isSpeaking ? (
              <>
                <span className="live-trigger-dot" style={{ background: '#9be57d' }} />
                <span>SPEAKING...</span>
              </>
            ) : isThinking ? (
              <>
                <span className="live-trigger-dot" style={{ background: '#7ec6f0' }} />
                <span>PROCESSING CONTEXT...</span>
              </>
            ) : continuousCapture ? (
              <>
                <span className="live-trigger-dot" />
                <span>CONTINUOUS CAPTURE ACTIVE · TAP ORB TO TALK</span>
              </>
            ) : (
              <>
                <span className="live-trigger-dot" />
                <span>READY · TAP ORB TO SPEAK OR TYPE BELOW</span>
              </>
            )}
          </div>
        </section>

        {/* ChatGPT Style Messages Feed */}
        <div className="live-messages-scroll">
          {messages.map((msg, i) => (
            <div key={i} className={`live-message-row ${msg.role}`}>
              <div className="live-msg-avatar">{msg.role === 'assistant' ? <Bot size={15} /> : <User size={15} />}</div>
              <div className="live-msg-bubble">
                <div>{msg.content}</div>

                {msg.action_executed?.type === 'workflow_compile_preview' && (
                  <div className="live-action-badge-card" style={{ marginTop: 10, display: 'block' }}>
                    {msg.action_executed.completed ? (
                      <div style={{ fontSize: 10, lineHeight: 1.5 }}>Compilation {msg.action_executed.result?.compiled ? 'succeeded and the skill is saved locally.' : 'did not produce a valid workflow.'} Run it only after reviewing its separate simulation and approval.</div>
                    ) : <>
                      <strong>Review the exact request before sending it to Nebius</strong>
                      <div style={{ fontSize: 9, opacity: 0.8, margin: '4px 0 8px' }}>Only the redacted task and workflow schema/tools are sent. Sources and memory are excluded.</div>
                      <pre style={{ margin: '4px 0 8px', padding: 8, background: '#0e1510', border: '1px solid #1e2e22', borderRadius: 4, font: '8px var(--mono)', color: '#97b89c', maxHeight: 180, overflow: 'auto' }}>{msg.action_executed.payload}</pre>
                      <label style={{ display: 'flex', gap: 6, alignItems: 'flex-start', fontSize: 9, marginBottom: 8 }}>
                        <input type="checkbox" checked={!!workflowConsents[msg.action_executed.preview_id]} onChange={event => setWorkflowConsents(current => ({ ...current, [msg.action_executed.preview_id]: event.target.checked }))} />
                        I reviewed this payload and approve sending it to Nebius Token Factory to create the skill.
                      </label>
                      <button className="button button-primary" disabled={!workflowConsents[msg.action_executed.preview_id] || workflowBusyId === msg.action_executed.preview_id} onClick={() => confirmChatWorkflow(msg.action_executed.preview_id, i)}>
                        {workflowBusyId === msg.action_executed.preview_id ? 'Compiling…' : 'Confirm and save skill'}
                      </button>
                    </>}
                  </div>
                )}

                {/* Action receipts */}
                {msg.action_executed && msg.action_executed.type !== 'workflow_compile_preview' && (
                  <div className="live-action-badge-card">
                    <div className="live-action-badge-left" style={{ width: '100%' }}>
                      {msg.action_executed.type === 'loop_created' && <Calendar size={14} color="#94d88e" />}
                      {msg.action_executed.type === 'draft_created' && <Zap size={14} color="#e0c068" />}
                      {msg.action_executed.type === 'scam_triaged' && <AlertCircle size={14} color="#e27c6f" />}
                      {msg.action_executed.type === 'tool_executed' && <Terminal size={14} color="#76d68b" />}
                      {msg.action_executed.type === 'tool_synthesized' && <Code size={14} color="#94e077" />}
                      {msg.action_executed.type === 'screen_perceived' && <Radio size={14} color="#7ccff0" />}
                      {msg.action_executed.type === 'device_agent_executed' && <Folder size={14} color="#72dec2" />}
                      <div style={{ flex: 1 }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                          <strong>{msg.action_executed.title || msg.action_executed.tool_name || msg.action_executed.type.replace('_', ' ').toUpperCase()}</strong>
                          {msg.action_executed.connector && (
                            <span style={{ fontSize: 7, font: '600 7px var(--mono)', background: '#25422d', color: '#aee494', padding: '1px 5px', borderRadius: 3 }}>
                              {msg.action_executed.connector}
                            </span>
                          )}
                          {msg.action_executed.rung_used && (
                            <span style={{ fontSize: 7, font: '600 7px var(--mono)', background: '#19332e', color: '#7ce4cf', padding: '1px 5px', borderRadius: 3 }}>
                              {msg.action_executed.rung_used}
                            </span>
                          )}
                          {msg.action_executed.verified && (
                            <span style={{ fontSize: 7, font: '600 7px var(--mono)', background: '#1c3924', color: '#97e88b', padding: '1px 5px', borderRadius: 3 }}>
                              POSTCONDITION VERIFIED
                            </span>
                          )}
                        </div>
                        <div style={{ fontSize: 9, opacity: 0.85, marginTop: 2 }}>
                        {msg.action_executed.message || 'Action result recorded.'}
                        {msg.action_executed.type === 'hermes_tool_executed' && msg.action_executed.output?.approval_required && !msg.action_executed.approval_completed && (
                          <div style={{ marginTop: 8 }}>
                            <pre style={{ padding: 7, background: '#0e1510', borderRadius: 4, font: '8px var(--mono)', maxHeight: 120, overflow: 'auto' }}>{JSON.stringify({ server: msg.action_executed.output.connector_name, tool: msg.action_executed.output.tool_name, arguments: msg.action_executed.output.args }, null, 2)}</pre>
                            <label style={{ display: 'flex', gap: 6, fontSize: 9, margin: '6px 0' }}><input type="checkbox" checked={!!externalApprovals[i]} onChange={event => setExternalApprovals(current => ({ ...current, [i]: event.target.checked }))} />I reviewed these arguments and approve sending them to this MCP server.</label>
                            <button className="button button-primary" disabled={!externalApprovals[i] || externalBusyIndex === i} onClick={() => confirmExternalTool(msg.action_executed.output, i)}>{externalBusyIndex === i ? 'Calling…' : 'Approve and run'}</button>
                          </div>
                        )}
                        </div>
                        {msg.action_executed.output && (
                          <details style={{ marginTop: 6 }}>
                            <summary style={{ cursor: 'pointer', font: '600 8px var(--mono)', color: '#88ab8e' }}>
                              Inspect Result Data
                            </summary>
                            <pre style={{ margin: '4px 0 0', padding: 8, background: '#0e1510', border: '1px solid #1e2e22', borderRadius: 4, font: '8px var(--mono)', color: '#97b89c', maxHeight: 130, overflowY: 'auto' }}>
                              {JSON.stringify(msg.action_executed.output, null, 2)}
                            </pre>
                          </details>
                        )}
                      </div>
                    </div>
                    {msg.action_executed.draft && (
                      <button
                        className="button button-soft"
                        style={{ fontSize: 8, padding: '3px 8px', alignSelf: 'flex-start' }}
                        onClick={() => copyToClipboard(msg.action_executed.draft, i)}
                      >
                        {copiedId === i ? <Check size={11} /> : <Copy size={11} />}
                        {copiedId === i ? 'Copied' : 'Copy Draft'}
                      </button>
                    )}
                  </div>
                )}

                {msg.model && (
                  <div style={{ fontSize: 7, font: 'var(--mono)', color: '#68826d', marginTop: 4 }}>
                    {msg.model}
                  </div>
                )}
              </div>
            </div>
          ))}

          {isThinking && (
            <div className="live-message-row assistant">
              <div className="live-msg-avatar"><Bot size={15} /></div>
              <div className="live-msg-bubble" style={{ color: '#88a88e', fontStyle: 'italic' }}>
                Checking local memory and actions...
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Quick Suggestion Pills */}
        <div className="live-suggestions-bar">
          {suggestions.map((text, idx) => (
            <button key={idx} className="live-suggestion-pill" onClick={() => handleSendMessage(text)}>
              {text}
            </button>
          ))}
        </div>

        {/* Input Bar */}
        <form
          className="live-input-bar"
          onSubmit={(e) => {
            e.preventDefault();
            handleSendMessage();
          }}
        >
          <input
            ref={inputRef}
            className="live-chat-input"
            placeholder={isListening ? 'Listening to your voice...' : 'Ask anything, capture commitments, or dictate thoughts...'}
            value={input}
            onChange={(e) => setInput(e.target.value)}
          />
          <button
            type="button"
            className={`live-mic-btn ${isListening ? 'active' : ''}`}
            onClick={toggleListening}
            title={isListening ? 'Stop listening' : 'Speak'}
          >
            {isListening ? <MicOff size={18} /> : <Mic size={18} />}
          </button>
          <button type="submit" className="live-send-btn" disabled={!input.trim() || isThinking || restoringChat} title="Send">
            <Send size={16} />
          </button>
        </form>
      </div>
    </div>
  );
}

// Global Launcher Button for Header / Topbar
export function LiveAssistantTrigger({ onClick, isActive }) {
  return (
    <button
      className={`live-trigger-pill ${isActive ? 'is-active' : ''}`}
      onClick={onClick}
      title="Open Threadline assistant"
    >
      <span className="live-trigger-dot" />
      <Sparkles size={13} />
      <span>Live Assistant</span>
    </button>
  );
}

