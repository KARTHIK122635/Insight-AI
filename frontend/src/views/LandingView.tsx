import React from 'react';
import Icon from '../components/Icon';
import BrandLogo from '../components/BrandLogo';

interface LandingViewProps {
  datasetsCount: number;
  activeDatasetName?: string;
  onStartUpload: () => void;
  onOpenDashboard: () => void;
  onLoadSample: (domain: string) => void;
}

export const LandingView: React.FC<LandingViewProps> = ({
  datasetsCount,
  activeDatasetName,
  onStartUpload,
  onOpenDashboard,
  onLoadSample,
}) => {
  const features = [
    {
      icon: 'upload-cloud',
      title: 'Instant Data Ingestion',
      desc: 'Upload CSV, Excel, Parquet, JSON, or SQLite files with automatic schema detection and delimiter inference.',
    },
    {
      icon: 'wrench',
      title: 'Non-Destructive Cleaning',
      desc: 'Audit missing values, duplicates, and IQR outliers with live previews while keeping your original file intact.',
    },
    {
      icon: 'bar-chart-2',
      title: 'Deterministic Statistics & Charts',
      desc: 'Powered by DuckDB and Pandas for exact descriptive metrics, correlation matrices, and auto-recommended ECharts.',
    },
    {
      icon: 'sparkles',
      title: 'AI Business Analyst',
      desc: 'Ask natural language questions and receive evidence-backed insights, root-cause findings, and executive stories.',
    },
    {
      icon: 'trending-up',
      title: 'What-If & Forecasting',
      desc: 'Simulate pricing, volume, discount, and cost adjustments with real-time projections.',
    },
    {
      icon: 'file-text',
      title: 'Multi-Format Exports',
      desc: 'Export executive reports as PDF, Excel (.xlsx), CSV, or Markdown, and download PNG charts anytime.',
    },
  ];

  const steps = [
    { num: '01', title: 'Upload Your Dataset', text: 'Drag and drop any CSV or Excel spreadsheet, or launch with an enterprise sample.' },
    { num: '02', title: 'Audit & Clean', text: 'Inspect quality scores, handle missing values, and remove duplicates safely.' },
    { num: '03', title: 'Explore Interactive Dashboards', text: 'Filter KPIs, inspect correlations, detect anomalies, and build custom charts.' },
    { num: '04', title: 'Export Executive Reports', text: 'Generate board-ready narratives and download PDF, Excel, or CSV summaries.' },
  ];

  return (
    <div className="max-w-7xl mx-auto space-y-10 pb-12">
      {/* Hero Section */}
      <section className="rounded-3xl border border-darkborder bg-darkpanel p-6 sm:p-10 shadow-xl">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-8">
          <div className="max-w-2xl space-y-5">
            <div className="inline-flex items-center space-x-2 px-3 py-1 rounded-full bg-indigo-500/10 border border-indigo-500/25 text-indigo-300 text-xs font-semibold">
              <BrandLogo size="sm" showText={false} />
              <span>AI-Powered Data Analytics Platform</span>
            </div>

            <h1 className="text-3xl sm:text-4xl font-extrabold text-white tracking-tight leading-tight">
              Turn Raw Spreadsheets Into Executive Decisions in Seconds.
            </h1>

            <p className="text-sm sm:text-base text-slate-300 leading-relaxed">
              InsightAI combines deterministic DuckDB analytics with AI-assisted storytelling. Upload a dataset to automatically profile columns, clean data quality issues, generate interactive dashboards, and export board-ready reports—no SQL or BI expertise required.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <button
                onClick={onStartUpload}
                className="px-5 py-3 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs sm:text-sm font-bold transition-all shadow-lg flex items-center space-x-2"
              >
                <Icon name="upload-cloud" className="w-4 h-4" />
                <span>Upload Dataset</span>
              </button>

              <button
                onClick={onOpenDashboard}
                className="px-5 py-3 rounded-xl bg-darksubpanel hover:bg-slate-800 border border-darkborder text-slate-200 text-xs sm:text-sm font-semibold transition-all flex items-center space-x-2"
              >
                <Icon name="layout-dashboard" className="w-4 h-4 text-indigo-400" />
                <span>Open Analytics Dashboard</span>
              </button>

              <button
                onClick={() => onLoadSample('retail')}
                className="px-4 py-3 rounded-xl border border-darkborder hover:border-indigo-500/40 text-slate-300 hover:text-white text-xs font-medium transition-all"
              >
                Try Retail Sample
              </button>
            </div>
          </div>

          {/* Live Platform Telemetry Card */}
          <div className="w-full lg:w-80 rounded-2xl border border-darkborder bg-darksubpanel p-5 space-y-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-400">Workspace Status</span>
              <span className="text-[11px] font-mono px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
                READY
              </span>
            </div>
            <div className="space-y-3 text-xs">
              <div className="flex items-center justify-between py-2 border-b border-darkborder">
                <span className="text-slate-400">Available Datasets</span>
                <span className="font-bold text-white font-mono">{datasetsCount}</span>
              </div>
              <div className="flex items-center justify-between py-2 border-b border-darkborder">
                <span className="text-slate-400">Active Dataset</span>
                <span className="font-semibold text-indigo-300 truncate max-w-[160px]">
                  {activeDatasetName || 'Sample Ready'}
                </span>
              </div>
              <div className="flex items-center justify-between py-2">
                <span className="text-slate-400">Compute Engine</span>
                <span className="font-mono text-slate-200">DuckDB + Pandas</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Feature Highlights */}
      <section className="space-y-4">
        <div>
          <h2 className="text-lg font-bold text-white">Core Platform Capabilities</h2>
          <p className="text-xs text-slate-400">Everything needed from raw ingestion to executive reporting.</p>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {features.map((f) => (
            <div key={f.title} className="p-5 rounded-2xl border border-darkborder bg-darkpanel space-y-2.5">
              <div className="w-9 h-9 rounded-xl bg-indigo-500/10 border border-indigo-500/20 flex items-center justify-center text-indigo-400">
                <Icon name={f.icon} className="w-4 h-4" />
              </div>
              <h3 className="text-sm font-bold text-white">{f.title}</h3>
              <p className="text-xs text-slate-400 leading-relaxed">{f.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* How It Works */}
      <section className="rounded-3xl border border-darkborder bg-darkpanel p-6 sm:p-8 space-y-5">
        <div>
          <h2 className="text-lg font-bold text-white">How InsightAI Works</h2>
          <p className="text-xs text-slate-400">Four structured steps from spreadsheet upload to boardroom report.</p>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {steps.map((s) => (
            <div key={s.num} className="p-4 rounded-2xl border border-darkborder bg-darksubpanel space-y-2">
              <span className="text-xs font-mono font-bold text-indigo-400">STEP {s.num}</span>
              <h3 className="text-sm font-bold text-white">{s.title}</h3>
              <p className="text-xs text-slate-400 leading-relaxed">{s.text}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Footer */}
      <footer className="pt-4 border-t border-darkborder flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-slate-500">
        <div className="flex items-center space-x-2">
          <BrandLogo size="sm" showText={false} />
          <span>InsightAI — AI-Powered Data Analytics Platform</span>
        </div>
        <div className="flex items-center space-x-4">
          <button onClick={onStartUpload} className="hover:text-slate-300 transition-colors">Upload Data</button>
          <button onClick={onOpenDashboard} className="hover:text-slate-300 transition-colors">Dashboard</button>
        </div>
      </footer>
    </div>
  );
};

export default LandingView;
