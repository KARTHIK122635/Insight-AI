import React from 'react';
import Icon from './Icon';
import BrandLogo from './BrandLogo';

interface HeaderProps {
  activeTabTitle: string;
  onRefresh: () => void;
  refreshing: boolean;
  onGoHome?: () => void;
  onTogglePresentation: () => void;
  isPresentation: boolean;
  onOpenCustomChartModal: () => void;
  onOpenAIAnalyst: () => void;
  onOpenShareModal?: () => void;
  userPermission?: string;
  currentUser?: any;
  onOpenAuthModal?: () => void;
  onOpenSecurityModal?: () => void;
  onLogout?: () => void;
  theme?: 'dark' | 'light';
  onToggleTheme?: () => void;
  onToggleMobileMenu?: () => void;
  showDatasetActions?: boolean;
}

export const Header: React.FC<HeaderProps> = ({
  activeTabTitle,
  onRefresh,
  refreshing,
  onGoHome,
  onTogglePresentation,
  isPresentation,
  onOpenCustomChartModal,
  onOpenAIAnalyst,
  onOpenShareModal,
  userPermission,
  currentUser,
  onOpenAuthModal,
  onOpenSecurityModal,
  onLogout,
  theme = 'dark',
  onToggleTheme,
  onToggleMobileMenu,
  showDatasetActions = true,
}) => {
  const [showUserMenu, setShowUserMenu] = React.useState(false);
  return (
    <header className="h-16 bg-[#0B0F19] border-b border-slate-800/80 px-4 sm:px-6 flex items-center justify-between z-20 flex-shrink-0">
      {/* Left: Mobile drawer button + Active workspace title & InsightAI Home Trigger */}
      <div className="flex items-center space-x-2.5 sm:space-x-3 min-w-0">
        {onToggleMobileMenu && (
          <button
            onClick={onToggleMobileMenu}
            className="md:hidden p-1.5 rounded-lg border border-slate-800 text-slate-300 hover:text-white"
            title="Open Navigation Menu"
          >
            <Icon name="layers" className="w-4 h-4" />
          </button>
        )}
        <div
          onClick={onGoHome}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && onGoHome && onGoHome()}
          className="flex items-center space-x-2 cursor-pointer hover:opacity-90 active:scale-95 transition-all select-none"
          title="Go to Home (Upload)"
        >
          <BrandLogo size="sm" showText={false} onClick={onGoHome} />
          <span className="font-extrabold text-sm text-white tracking-tight hidden sm:inline-block">
            Insight<span className="bg-gradient-to-r from-sky-400 via-indigo-300 to-purple-400 bg-clip-text text-transparent">AI</span>
          </span>
        </div>
        <div className="h-5 w-px bg-slate-800" />
        <h1 className="text-sm font-semibold text-white tracking-tight flex items-center space-x-2">
          <span>{activeTabTitle}</span>
        </h1>
      </div>

      {/* Right: Actions (Cleaned, uncluttered executive toolbar) */}
      <div className="flex items-center space-x-2">
        {/* Universal Refresh Button */}
        <button
          onClick={onRefresh}
          disabled={refreshing}
          className="flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-800 hover:border-slate-700 text-xs font-medium text-slate-300 hover:text-white transition-all shadow-sm"
          title="Refresh analytical queries and re-execute DuckDB cache"
        >
          <Icon name="refresh-cw" className={`w-3.5 h-3.5 text-slate-400 ${refreshing ? 'animate-spin' : ''}`} />
          <span>Refresh</span>
        </button>

        {/* Presentation Mode */}
        <button
          onClick={onTogglePresentation}
          className={`hidden lg:flex items-center space-x-1.5 px-3 py-1.5 rounded-lg border text-xs font-medium transition-all ${
            isPresentation
              ? 'bg-indigo-600 text-white border-indigo-500'
              : 'bg-slate-900 border-slate-800 hover:border-slate-700 text-slate-300 hover:text-white'
          }`}
          title="Toggle Fullscreen Executive Presentation"
        >
          <Icon name="presentation" className="w-3.5 h-3.5 text-slate-400" />
          <span>Presentation</span>
        </button>

        {/* Share Dataset Button */}
        {showDatasetActions && onOpenShareModal && (
          <button
            onClick={onOpenShareModal}
            className="flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-800 hover:border-indigo-500/60 text-xs font-medium text-slate-200 hover:text-white transition-all shadow-sm group"
            title="Share this dataset with colleagues (Generate View or Editor link)"
          >
            <Icon name="share-2" className="w-3.5 h-3.5 text-indigo-400 group-hover:text-indigo-300" />
            <span>Share</span>
            {userPermission && userPermission !== 'owner' && (
              <span className={`text-[10px] px-1.5 py-0.5 rounded uppercase tracking-wider font-semibold ${
                userPermission === 'editor'
                  ? 'bg-emerald-950/60 text-emerald-300 border border-emerald-500/30'
                  : 'bg-slate-800 text-slate-400 border border-slate-700'
              }`}>
                {userPermission}
              </span>
            )}
          </button>
        )}

        {/* Add Custom Chart */}
        {showDatasetActions && (
          <button
            onClick={onOpenCustomChartModal}
            className="hidden md:flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-xs font-medium text-white transition-all shadow-sm"
          >
            <Icon name="plus" className="w-3.5 h-3.5 text-white" />
            <span>Add Custom Chart</span>
          </button>
        )}

        {/* Ask AI Analyst */}
        <button
          onClick={onOpenAIAnalyst}
          className="flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-800 hover:border-indigo-500/50 text-xs font-medium text-indigo-300 hover:text-indigo-200 transition-colors"
        >
          <Icon name="sparkles" className="w-3.5 h-3.5 text-indigo-400" />
          <span className="hidden sm:inline">Ask AI Analyst</span>
        </button>

        {/* Theme Toggle */}
        {onToggleTheme && (
          <button
            onClick={onToggleTheme}
            className="px-2.5 py-1.5 rounded-lg bg-slate-900 border border-slate-800 hover:border-slate-700 text-xs font-medium text-slate-300 hover:text-white transition-colors"
            title={`Switch to ${theme === 'dark' ? 'Light' : 'Dark'} Mode`}
          >
            {theme === 'dark' ? '☀️' : '🌙'}
          </button>
        )}

        {/* User Authentication & Profile Section */}
        {currentUser?.email ? (
          <div className="relative">
            <button
              onClick={() => setShowUserMenu(!showUserMenu)}
              className="flex items-center space-x-2 pl-2 pr-2.5 py-1 rounded-xl bg-slate-900 border border-slate-800 hover:border-indigo-500/50 text-xs text-slate-200 hover:text-white transition-all shadow-sm"
              title="View Account Profile & Security"
            >
              {currentUser.picture ? (
                <img
                  src={currentUser.picture}
                  alt={currentUser.name}
                  className="w-6 h-6 rounded-lg object-cover ring-1 ring-indigo-500/40"
                />
              ) : (
                <div className="w-6 h-6 rounded-lg bg-indigo-600 text-white font-bold text-[10px] flex items-center justify-center">
                  {(currentUser.name || currentUser.email)[0].toUpperCase()}
                </div>
              )}
              <span className="font-semibold max-w-[90px] truncate hidden md:inline">
                {currentUser.name || currentUser.email.split('@')[0]}
              </span>
              <span className="text-[10px] text-slate-500">▼</span>
            </button>

            {showUserMenu && (
              <div
                className="absolute right-0 mt-2 w-60 rounded-2xl bg-[#0e1320] border border-slate-800 shadow-2xl py-3 px-4 z-50 space-y-3"
                onMouseLeave={() => setShowUserMenu(false)}
              >
                <div className="pb-2 border-b border-slate-800/80">
                  <p className="text-xs font-bold text-white truncate">{currentUser.name || 'Analytics User'}</p>
                  <p className="text-[11px] text-slate-400 truncate">{currentUser.email}</p>
                  <span className="mt-1.5 inline-block text-[9px] px-2 py-0.5 rounded-md font-mono font-bold bg-indigo-500/15 text-indigo-300 border border-indigo-500/30">
                    {currentUser.role || 'Data Analyst'}
                  </span>
                </div>
                <div className="space-y-1">
                  {onOpenSecurityModal && (
                    <button
                      onClick={() => {
                        setShowUserMenu(false);
                        onOpenSecurityModal();
                      }}
                      className="w-full text-left flex items-center space-x-2 px-2.5 py-1.5 rounded-lg hover:bg-slate-800/60 text-xs text-slate-300 hover:text-white"
                    >
                      <Icon name="key" className="w-3.5 h-3.5 text-indigo-400" />
                      <span>Security &amp; API Keys</span>
                    </button>
                  )}
                  {onLogout && (
                    <button
                      onClick={() => {
                        setShowUserMenu(false);
                        onLogout();
                      }}
                      className="w-full text-left flex items-center space-x-2 px-2.5 py-1.5 rounded-lg hover:bg-rose-500/10 text-xs text-rose-400 hover:text-rose-300"
                    >
                      <Icon name="log-out" className="w-3.5 h-3.5 text-rose-400" />
                      <span>Sign Out</span>
                    </button>
                  )}
                </div>
              </div>
            )}
          </div>
        ) : (
          <button
            onClick={onOpenAuthModal}
            className="flex items-center space-x-1.5 px-3 py-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-bold transition-all shadow-sm"
            title="Sign in to your private analytics workspace"
          >
            <Icon name="shield" className="w-3.5 h-3.5 text-white" />
            <span>Sign In</span>
          </button>
        )}

      </div>
    </header>
  );
};

export default Header;
