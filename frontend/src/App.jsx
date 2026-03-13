import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { 
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, 
  LineChart, Line, PieChart, Pie, Cell, AreaChart, Area, Legend, LabelList, Brush,
  ComposedChart
} from 'recharts';
import { 
  Database,  Search, Send, LayoutDashboard, FileText, ChevronRight, Upload, Activity, Terminal, ExternalLink, 
  RefreshCcw, AlertCircle, CloudAlert, CheckCircle2, Brain, Sparkles
} from 'lucide-react';
import './App.css';

const API_BASE = "http://localhost:8000";
const ACCENT_PALETTE = ['#6366f1', '#10b981', '#f59e0b', '#ec4899', '#8b5cf6', '#3b82f6'];

function App() {
  const [datasets, setDatasets] = useState([]);
  const [selectedDataset, setSelectedDataset] = useState("");
  const [query, setQuery] = useState("");
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [rateLimited, setRateLimited] = useState(false);
  const [cooldown, setCooldown] = useState(0);
  const fileInputRef = useRef(null);
  const scrollRef = useRef(null);

  useEffect(() => { 
    fetchDatasets(); 
  }, []);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [history]);

  useEffect(() => {
    let timer;
    if (cooldown > 0) {
      timer = setInterval(() => setCooldown(c => c - 1), 1000);
    } else {
      setRateLimited(false);
    }
    return () => clearInterval(timer);
  }, [cooldown]);

  const fetchDatasets = async () => {
    try {
      const resp = await axios.get(`${API_BASE}/datasets`);
      setDatasets(resp.data.datasets);
      if (resp.data.datasets.length > 0 && !selectedDataset) {
        setSelectedDataset(resp.data.datasets[0]);
      }
    } catch (err) { console.error("Failed to fetch datasets", err); }
  };

  useEffect(() => {
    if (selectedDataset) {
      fetchHistory(selectedDataset);
    }
  }, [selectedDataset]);

  const fetchHistory = async (datasetName = "") => {
    try {
      const url = datasetName ? `${API_BASE}/history?dataset=${datasetName}` : `${API_BASE}/history`;
      const resp = await axios.get(url);
      setHistory(resp.data.history);
    } catch (err) { console.error("Failed to fetch history", err); }
  };

  const handleUpload = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const formData = new FormData();
    formData.append("file", file);
    setIsUploading(true);
    try {
      await axios.post(`${API_BASE}/upload`, formData);
      await fetchDatasets();
      setSelectedDataset(file.name);
    } catch (err) { alert("Upload failed: " + err.message); }
    finally { setIsUploading(false); }
  };

  const handleQuery = async () => {
    if (!query || !selectedDataset || rateLimited) return;
    setLoading(true);
    try {
      const resp = await axios.post(`${API_BASE}/query`, {
        dataset: selectedDataset,
        query: query
      });
      setHistory([...history, resp.data]);
      setQuery("");
    } catch (err) { 
      if (err.response?.status === 429) {
        setRateLimited(true);
        setCooldown(20); // Standard Gemini free tier cooldown approx
      } else {
        alert("Query failed: " + err.message); 
      }
    }
    finally { setLoading(false); }
  };

const CustomTooltip = ({ active, payload, label }) => {
  if (active && payload && payload.length) {
    return (
      <div style={{ background: '#18181b', border: '1px solid var(--border)', padding: '0.75rem', borderRadius: '8px', boxShadow: '0 10px 15px -3px rgba(0,0,0,0.1)' }}>
        <p style={{ margin: 0, fontSize: '0.75rem', color: 'var(--text-muted)', marginBottom: '0.5rem' }}>{label}</p>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
          {payload.map((entry, index) => (
            <div key={index} style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <div style={{ width: 8, height: 8, borderRadius: '50%', background: entry.color || entry.fill }} />
              <p style={{ margin: 0, fontSize: '0.85rem', fontWeight: 600, color: '#fff' }}>
                <span style={{ color: 'var(--text-muted)', fontWeight: 400 }}>{entry.name}:</span> {entry.value.toLocaleString()}
              </p>
            </div>
          ))}
        </div>
      </div>
    );
  }
  return null;
};

const InsightCard = ({ item }) => {
  const { chart_type, data, sql, explanation } = item;
  const [showThinking, setShowThinking] = useState(false);

  if (!data || data.length === 0) return null;
  const dataKeys = Object.keys(data[0]);
  
  // Intelligence: Auto-detect numeric vs categorical columns
  // IMPROVEMENT: Treat ID columns as categorical even if they are numeric
  const numericKeys = dataKeys.filter(key => 
    typeof data[0][key] === 'number' && 
    !key.toLowerCase().endsWith('_id') && 
    !key.toLowerCase().endsWith('id') &&
    key.toLowerCase() !== 'year'
  );
  
  const categoricalKeys = dataKeys.filter(key => 
    typeof data[0][key] !== 'number' || 
    key.toLowerCase().endsWith('_id') || 
    key.toLowerCase().endsWith('id') ||
    key.toLowerCase() === 'year'
  );
  
  const xKey = categoricalKeys[0] || dataKeys[0];
  const yKeys = numericKeys.length > 0 ? numericKeys : [dataKeys[1] || dataKeys[0]];

  // Helper: Format large numbers (1200 -> 1.2k)
  const formatYAxis = (tickItem) => {
    if (tickItem >= 1000000) return `${(tickItem / 1000000).toFixed(1)}M`;
    if (tickItem >= 1000) return `${(tickItem / 1000).toFixed(1)}k`;
    return tickItem;
  };

  const renderChart = () => {
    const isDense = data.length > 15;
    const commonProps = {
      margin: { top: 20, right: 30, left: 0, bottom: 20 }
    };

    const renderLegend = () => (
      <Legend 
        verticalAlign="top" 
        height={36} 
        iconType="circle" 
        wrapperStyle={{ 
          paddingBottom: '20px', 
          fontSize: '12px', 
          fontWeight: 500,
          color: 'var(--text-muted)'
        }} 
      />
    );
    switch(chart_type) {
      case 'LineChart':
        return (
          <LineChart data={data} {...commonProps}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" vertical={false} />
            <XAxis dataKey={xKey} stroke="#52525b" fontSize={11} tickMargin={10} axisLine={false} tickLine={false} />
            <YAxis stroke="#52525b" fontSize={11} axisLine={false} tickLine={false} tickFormatter={formatYAxis} />
            <Tooltip content={<CustomTooltip />} cursor={{ stroke: 'var(--primary)', strokeWidth: 1 }} />
            {renderLegend()}
            {yKeys.map((key, i) => (
              <Line 
                key={key} 
                name={key}
                type="monotone" 
                dataKey={key} 
                stroke={ACCENT_PALETTE[i % ACCENT_PALETTE.length]} 
                strokeWidth={3} 
                dot={{ r: 4, strokeWidth: 2, fill: '#18181b' }} 
                activeDot={{ r: 6, strokeWidth: 0 }} 
                animationDuration={1500}
              />
            ))}
            {isDense && <Brush dataKey={xKey} height={30} stroke="var(--primary)" fill="#18181b" />}
          </LineChart>
        );
      case 'AreaChart':
        return (
          <AreaChart data={data} {...commonProps}>
            <defs>
              {yKeys.map((key, i) => (
                <linearGradient key={`grad-${key}`} id={`grad-${i}`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={ACCENT_PALETTE[i % ACCENT_PALETTE.length]} stopOpacity={0.3}/>
                  <stop offset="95%" stopColor={ACCENT_PALETTE[i % ACCENT_PALETTE.length]} stopOpacity={0}/>
                </linearGradient>
              ))}
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" vertical={false} />
            <XAxis dataKey={xKey} stroke="#52525b" fontSize={11} axisLine={false} tickLine={false} />
            <YAxis stroke="#52525b" fontSize={11} axisLine={false} tickLine={false} tickFormatter={formatYAxis} />
            <Tooltip content={<CustomTooltip />} />
            {renderLegend()}
            {yKeys.map((key, i) => (
              <Area 
                key={key} 
                name={key}
                type="monotone" 
                dataKey={key} 
                stroke={ACCENT_PALETTE[i % ACCENT_PALETTE.length]} 
                fill={`url(#grad-${i})`} 
                strokeWidth={3} 
                animationDuration={1500}
              />
            ))}
            {isDense && <Brush dataKey={xKey} height={30} stroke="var(--primary)" fill="#18181b" />}
          </AreaChart>
        );
      case 'PieChart':
        return (
          <PieChart {...commonProps}>
            <Pie 
              data={data} 
              innerRadius="60%" 
              outerRadius="80%" 
              paddingAngle={5} 
              dataKey={yKeys[0]} 
              nameKey={xKey}
              animationBegin={0}
              animationDuration={1500}
            >
              {data.map((entry, index) => (
                <Cell key={`cell-${index}`} fill={ACCENT_PALETTE[index % ACCENT_PALETTE.length]} stroke="rgba(255,255,255,0.1)" />
              ))}
            </Pie>
            <Tooltip content={<CustomTooltip />} />
            <Legend verticalAlign="bottom" height={36} iconType="circle" />
          </PieChart>
        );
      case 'ComposedChart':
        return (
          <ComposedChart data={data} {...commonProps}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" vertical={false} />
            <XAxis dataKey={xKey} stroke="#52525b" fontSize={11} axisLine={false} tickLine={false} tickMargin={10} />
            <YAxis stroke="#52525b" fontSize={11} axisLine={false} tickLine={false} tickFormatter={formatYAxis} />
            <Tooltip content={<CustomTooltip />} />
            {renderLegend()}
            {yKeys.map((key, i) => (
              <React.Fragment key={key}>
                <Bar 
                  dataKey={key} 
                  name={`${key} (Bar)`} 
                  fill={ACCENT_PALETTE[i % ACCENT_PALETTE.length]} 
                  radius={[4, 4, 0, 0]} 
                  animationDuration={1500}
                />
                <Line 
                   type="monotone" 
                   dataKey={key} 
                   name={`${key} (Line)`} 
                   stroke={ACCENT_PALETTE[(i + 1) % ACCENT_PALETTE.length]} 
                   strokeWidth={3} 
                   dot={{ r: 4 }}
                   animationDuration={1500}
                />
              </React.Fragment>
            ))}
            {isDense && <Brush dataKey={xKey} height={30} stroke="var(--primary)" fill="#18181b" />}
          </ComposedChart>
        );
      default:
        return (
          <BarChart data={data} {...commonProps}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" vertical={false} />
            <XAxis dataKey={xKey} stroke="#52525b" fontSize={11} axisLine={false} tickLine={false} tickMargin={10} />
            <YAxis stroke="#52525b" fontSize={11} axisLine={false} tickLine={false} tickFormatter={formatYAxis} />
            <Tooltip content={<CustomTooltip />} cursor={{ fill: 'rgba(255,255,255,0.03)' }} />
            {renderLegend()}
            {yKeys.map((key, i) => (
              <Bar 
                key={key} 
                name={key}
                dataKey={key} 
                fill={ACCENT_PALETTE[i % ACCENT_PALETTE.length]} 
                radius={[4, 4, 0, 0]} 
                animationDuration={1500}
              >
                {!isDense && (
                  <LabelList 
                    dataKey={key} 
                    position="top" 
                    fill="var(--text-muted)" 
                    fontSize={10} 
                    formatter={formatYAxis}
                    offset={10}
                  />
                )}
              </Bar>
            ))}
            {isDense && <Brush dataKey={xKey} height={30} stroke="var(--primary)" fill="#18181b" />}
          </BarChart>
        );
    }
  };

  return (
    <div className="insight-card">
      <div className="insight-header">
        <div className="title-row">
          <h3 className="insight-query">{item.query}</h3>
          {item.thinking && (
            <button 
              className={`thinking-toggle ${showThinking ? 'active' : ''}`}
              onClick={() => setShowThinking(!showThinking)}
              title="View Thinking Process"
            >
              <Brain size={16} />
              <span>Reasoning</span>
            </button>
          )}
        </div>
        <p className="explanation-block">{explanation}</p>
      </div>

      {showThinking && item.thinking && (
        <div className="thinking-layer">
          <div className="thinking-label">
            <Sparkles size={12} />
            <span>Agentic Reasoning</span>
          </div>
          <p className="thinking-content">{item.thinking}</p>
        </div>
      )}

      <div style={{ width: '100%', height: 350, margin: '1.5rem 0', overflow: 'hidden' }}>
        <ResponsiveContainer width="100%" height="100%" minWidth={0} minHeight={0} debounce={50}>
          {renderChart()}
        </ResponsiveContainer>
      </div>
      <div className="dev-info">
        <div className="dev-label">
          <Terminal size={12} />
          <span>Execution Intelligence</span>
        </div>
        <pre className="sql-code">{sql}</pre>
      </div>
    </div>
  );
};

  return (
    <div className="app-container">
      <aside className="sidebar">
        <div className="logo-container">
          <div className="logo">
            <div className="logo-icon">
              <Activity size={20} color="#fff" />
            </div>
            <span>Aura Analytics</span>
          </div>
        </div>
        
        <div className="nav-section">
          <div className="nav-label">Datasets</div>
          <div className="dataset-list">
            {datasets.map(ds => (
              <div 
                key={ds}
                onClick={() => setSelectedDataset(ds)}
                className={`dataset-item ${selectedDataset === ds ? 'active' : ''}`}
              >
                <FileText size={16} />
                <span>{ds.replace('.csv', '')}</span>
                {selectedDataset === ds && <ChevronRight size={14} style={{ marginLeft: 'auto' }} />}
              </div>
            ))}
          </div>
        </div>

        <button onClick={() => fileInputRef.current.click()} className="upload-btn">
          <Upload size={18} />
          <span>{isUploading ? "Uploading..." : "Upload Dataset"}</span>
        </button>
        <input type="file" ref={fileInputRef} style={{ display: 'none' }} accept=".csv" onChange={handleUpload} />
      </aside>

      <main className="main-content">
        <div className="scroll-area" ref={scrollRef}>
          <div className="content-wrapper">
            <header className="header">
              <h2>Insight Dashboard</h2>
              <div className="active-badge">
                <Database size={14} />
                <span>{selectedDataset || "Select Source"}</span>
              </div>
            </header>

            {history.length === 0 ? (
              <div className="empty-state">
                <LayoutDashboard size={48} style={{ marginBottom: '1rem', opacity: 0.2 }} />
                <h3>Ready for Analysis</h3>
                <p>Type a question below to extract insights from your current dataset.</p>
              </div>
            ) : (
              <div className="insight-stream">
                {history.map((item, idx) => (
                  <InsightCard key={idx} item={item} />
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="chat-container">
          {rateLimited && (
            <div className="cooldown-notice fade-in" style={{ padding: '0.75rem 1rem', background: 'rgba(239, 68, 68, 0.1)', border: '1px solid rgba(239, 68, 68, 0.2)', borderRadius: '8px', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.75rem', color: '#ef4444', fontSize: '0.85rem' }}>
              <Terminal size={14} />
              <span>Neural engine cooling down. Ready in <b>{cooldown}s</b>. (Free Tier Rate Limit)</span>
            </div>
          )}
          <div className="chat-wrapper" style={{ opacity: rateLimited ? 0.6 : 1, transition: 'opacity 0.3s ease' }}>
            <Sparkles size={18} style={{ color: loading ? 'var(--primary)' : 'var(--text-muted)' }} />
            <input 
              className="chat-input"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={rateLimited ? `System paused for ${cooldown}s...` : "Ask anything about your data..."}
              onKeyDown={(e) => e.key === 'Enter' && handleQuery()}
              disabled={rateLimited || loading}
            />
            <button className="send-action" onClick={handleQuery} disabled={loading || !selectedDataset || rateLimited}>
              {loading ? <div className="loader" /> : <Send size={18} />}
            </button>
          </div>
        </div>
      </main>
    </div>
  );
}

export default App;
