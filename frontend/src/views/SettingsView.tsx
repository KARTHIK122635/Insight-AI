import React, { useState } from 'react';
import Icon from '../components/Icon';
import * as api from '../services/api';

interface SettingsViewProps {
  theme: 'dark' | 'light';
  onToggleTheme: (theme: 'dark' | 'light') => void;
  currentUser: any;
  onOpenAuthModal: () => void;
  onOpenSecurityModal: () => void;
  onLogout: () => void;
  datasets: any[];
  activeDatasetId: string;
  onSelectDataset: (id: string) => void;
  onRefreshDatasets: () => Promise<void>;
  onDeleteDataset: (id: string) => Promise<void>;
  onNotify: (msg: string) => void;
}

export const SettingsView: React.FC<SettingsViewProps> = ({
  theme,
  onToggleTheme,
  currentUser,
  onOpenAuthModal,
  onOpenSecurityModal,
  onLogout,
  datasets,
  activeDatasetId,
  onSelectDataset,
  onRefreshDatasets,
  onDeleteDataset,
  onNotify,
}) => {
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameInput, setRenameInput] = useState('');
  const [busyId, setBusyId] = useState<string | null>(null);

  const handleRenameSubmit = async (id: string) => {
    if (!renameInput.trim()) return;
    setBusyId(id);
    try {
      await api.renameDataset(id, renameInput.trim());
      await onRefreshDatasets();
      setRenamingId(null);
      onNotify('Dataset renamed successfully.');
    } catch (err: any) {
      alert(err.message || 'Rename failed');
    } finally {
      setBusyId(null);
    }
  };

  const handleResetDataset = async (id: string) => {
    setBusyId(id);
    try {
      await api.resetDataset(id);
      await onRefreshDatasets();
      onNotify('Dataset restored to original uploaded state.');
    } catch (err: any) {
      alert(err.message || 'Reset failed');
    } finally {
      setBusyId(null);
    }
  };

  const handleDownload = async (id: string, name: string, version: 'original' | 'cleaned', format: 'csv' | 'xlsx') => {
    setBusyId(id);
    try {
      await api.downloadAuthenticatedFile(
        `/api/datasets/${id}/export?version=${version}&format=${format}`,
        `${version}_${name}.${format}`
      );
      onNotify(`Downloaded ${version} ${format.toUpperCase()} dataset.`);
    } catch (err: any) {
      alert(err.message || 'Export failed');
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="max-w-5xl mx-auto space-y-6 pb-12">
      <div>
        <h2 className="text-xl font-bold text-white">Platform Settings &amp; Data Management</h2>
        <p className="text-xs text-slate-400 mt-1">
          Configure appearance, manage your account, and export or reset datasets.
        </p>
      </div>

      {/* Appearance & Theme */}
      <section className="rounded-2xl border border-darkborder bg-darkpanel p-5 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-sm font-bold text-white">Appearance &amp; Theme</h3>
            <p className="text-xs text-slate-400">Switch between Dark and Light interface modes.</p>
          </div>
          <div className="flex items-center space-x-2 bg-darksubpanel p-1 rounded-xl border border-darkborder">
            <button
              onClick={() => onToggleTheme('light')}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                theme === 'light' ? 'bg-indigo-600 text-white shadow' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              Light Mode
            </button>
            <button
              onClick={() => onToggleTheme('dark')}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                theme === 'dark' ? 'bg-indigo-600 text-white shadow' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              Dark Mode
            </button>
          </div>
        </div>
      </section>

      {/* Account & Profile */}
      <section className="rounded-2xl border border-darkborder bg-darkpanel p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-center space-x-3">
            <div className="w-10 h-10 rounded-xl bg-indigo-600/20 border border-indigo-500/30 flex items-center justify-center text-indigo-400 font-bold">
              {currentUser?.email ? (currentUser.name || currentUser.email)[0].toUpperCase() : <Icon name="shield" className="w-5 h-5" />}
            </div>
            <div>
              <h3 className="text-sm font-bold text-white">
                {currentUser?.email ? currentUser.name : 'Guest Workspace Session'}
              </h3>
              <p className="text-xs text-slate-400">
                {currentUser?.email ? `${currentUser.email} • ${currentUser.role || 'Data Analyst'}` : 'Sign in to isolate and persist private workspaces.'}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {currentUser?.email ? (
              <>
                <button
                  onClick={onOpenSecurityModal}
                  className="px-3.5 py-2 rounded-xl border border-darkborder bg-darksubpanel hover:border-indigo-500/50 text-xs font-semibold text-slate-200"
                >
                  API Keys &amp; Security
                </button>
                <button
                  onClick={onLogout}
                  className="px-3.5 py-2 rounded-xl border border-rose-500/30 bg-rose-500/10 hover:bg-rose-500/20 text-xs font-semibold text-rose-300"
                >
                  Sign Out
                </button>
              </>
            ) : (
              <button
                onClick={onOpenAuthModal}
                className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-xs font-bold text-white"
              >
                Sign In / Create Account
              </button>
            )}
          </div>
        </div>
      </section>

      {/* Dataset Management */}
      <section className="rounded-2xl border border-darkborder bg-darkpanel p-5 space-y-4">
        <div>
          <h3 className="text-sm font-bold text-white">Dataset Management</h3>
          <p className="text-xs text-slate-400">
            Rename datasets, download original or cleaned files, or reset cleaning changes.
          </p>
        </div>

        {datasets.length === 0 ? (
          <div className="p-6 text-center text-xs text-slate-400 border border-dashed border-darkborder rounded-xl">
            No datasets loaded yet. Upload a CSV or Excel file to manage it here.
          </div>
        ) : (
          <div className="space-y-3">
            {datasets.map((ds) => {
              const isActive = ds.id === activeDatasetId;
              const isBusy = busyId === ds.id;
              return (
                <div
                  key={ds.id}
                  className={`p-4 rounded-xl border transition-all flex flex-col lg:flex-row lg:items-center justify-between gap-4 ${
                    isActive ? 'border-indigo-500/50 bg-indigo-500/5' : 'border-darkborder bg-darksubpanel'
                  }`}
                >
                  <div className="min-w-0 space-y-1">
                    {renamingId === ds.id ? (
                      <div className="flex items-center space-x-2">
                        <input
                          type="text"
                          value={renameInput}
                          onChange={(e) => setRenameInput(e.target.value)}
                          className="px-2.5 py-1 rounded-lg bg-darkbg border border-indigo-500 text-xs text-white focus:outline-none"
                          placeholder="Dataset name"
                        />
                        <button
                          onClick={() => handleRenameSubmit(ds.id)}
                          disabled={isBusy}
                          className="px-2.5 py-1 rounded-lg bg-indigo-600 text-white text-xs font-semibold"
                        >
                          Save
                        </button>
                        <button
                          onClick={() => setRenamingId(null)}
                          className="px-2 py-1 rounded-lg border border-darkborder text-slate-400 text-xs"
                        >
                          Cancel
                        </button>
                      </div>
                    ) : (
                      <div className="flex items-center space-x-2">
                        <button
                          onClick={() => onSelectDataset(ds.id)}
                          className="text-sm font-bold text-white hover:text-indigo-300 truncate text-left"
                        >
                          {ds.name}
                        </button>
                        {isActive && (
                          <span className="text-[10px] px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-300 border border-indigo-500/30 font-semibold">
                            Active
                          </span>
                        )}
                        {ds.is_cleaned && (
                          <span className="text-[10px] px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 font-semibold">
                            Cleaned
                          </span>
                        )}
                      </div>
                    )}
                    <p className="text-[11px] text-slate-400 font-mono">
                      {ds.rows?.toLocaleString() || 0} rows • {ds.columns || 0} cols • Quality {ds.quality_score ?? 100}/100 ({ds.quality_grade || 'A+'})
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {!ds.is_sample && (
                      <button
                        onClick={() => {
                          setRenamingId(ds.id);
                          setRenameInput(ds.name);
                        }}
                        className="px-2.5 py-1.5 rounded-lg border border-darkborder hover:border-slate-600 text-[11px] text-slate-300"
                      >
                        Rename
                      </button>
                    )}

                    <button
                      onClick={() => handleDownload(ds.id, ds.name, 'original', 'csv')}
                      disabled={isBusy}
                      className="px-2.5 py-1.5 rounded-lg border border-darkborder hover:border-indigo-500/40 text-[11px] text-slate-300"
                    >
                      Original CSV
                    </button>

                    <button
                      onClick={() => handleDownload(ds.id, ds.name, 'cleaned', 'csv')}
                      disabled={isBusy}
                      className="px-2.5 py-1.5 rounded-lg border border-darkborder hover:border-emerald-500/40 text-[11px] text-slate-300"
                    >
                      Cleaned CSV
                    </button>

                    <button
                      onClick={() => handleDownload(ds.id, ds.name, 'cleaned', 'xlsx')}
                      disabled={isBusy}
                      className="px-2.5 py-1.5 rounded-lg border border-darkborder hover:border-cyan-500/40 text-[11px] text-slate-300"
                    >
                      Excel (.xlsx)
                    </button>

                    {ds.is_cleaned && (
                      <button
                        onClick={() => handleResetDataset(ds.id)}
                        disabled={isBusy}
                        className="px-2.5 py-1.5 rounded-lg border border-amber-500/30 text-[11px] text-amber-300 hover:bg-amber-500/10"
                      >
                        Reset Original
                      </button>
                    )}

                    {!ds.is_sample && (
                      <button
                        onClick={() => onDeleteDataset(ds.id)}
                        disabled={isBusy}
                        className="px-2.5 py-1.5 rounded-lg border border-rose-500/30 text-[11px] text-rose-300 hover:bg-rose-500/10"
                      >
                        Delete
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
};

export default SettingsView;
