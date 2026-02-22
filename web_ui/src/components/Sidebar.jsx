import React from 'react'
import {
    Music,
    Mic2,
    Waves,
    Video,
    Database,
    RefreshCw,
    Server
} from 'lucide-react'

const NavItem = ({ id, label, icon: Icon, active, onClick }) => (
    <button
        onClick={() => onClick(id)}
        className={`w-full flex items-center space-x-3 px-4 py-3 rounded-lg transition-all duration-200 group
      ${active
                ? 'bg-blue-600/20 text-blue-400 border border-blue-500/30 shadow-lg shadow-blue-900/20'
                : 'text-slate-400 hover:bg-slate-800 hover:text-slate-200'
            }`}
    >
        <Icon size={20} className={active ? 'text-blue-400' : 'text-slate-500 group-hover:text-slate-300'} />
        <span className="font-medium text-sm">{label}</span>
    </button>
)

export default function Sidebar({ activeTab, setActiveTab, backendStatus }) {
    const menuItems = [
        { id: 'audio', label: 'Audio Source', icon: Music },
        { id: 'lyrics', label: 'Lyrics Editor', icon: Mic2 },
        { id: 'sync', label: 'Lyrics Sync', icon: RefreshCw },
        { id: 'visualizer', label: 'Visualizer', icon: Waves },
        { id: 'ai_video', label: 'AI Video', icon: Video },
        { id: 'veo3', label: 'Veo3 Dataset', icon: Database },
    ]

    const statusColor = {
        'Online': 'bg-green-500',
        'Offline': 'bg-red-500',
        'Connecting...': 'bg-yellow-500',
        'Error': 'bg-red-500'
    }[backendStatus] || 'bg-slate-500'

    return (
        <aside className="w-64 bg-slate-950 flex flex-col border-r border-slate-900">
            {/* Header */}
            <div className="p-6 border-b border-slate-900/50">
                <h1 className="text-xl font-bold bg-gradient-to-r from-blue-400 to-purple-500 bg-clip-text text-transparent flex items-center gap-2">
                    <Video className="text-blue-500" />
                    <span>AVS Studio</span>
                </h1>
            </div>

            {/* Navigation */}
            <nav className="flex-1 p-4 space-y-1 overflow-y-auto custom-scrollbar">
                {menuItems.map((item) => (
                    <NavItem
                        key={item.id}
                        {...item}
                        active={activeTab === item.id}
                        onClick={setActiveTab}
                    />
                ))}
            </nav>

            {/* Footer Status */}
            <div className="p-4 border-t border-slate-900 bg-slate-900/20">
                <div className="flex items-center space-x-3 px-3 py-2 rounded bg-slate-900 border border-slate-800/50">
                    <Server size={16} className="text-slate-500" />
                    <div className="flex-1">
                        <div className="text-xs text-slate-500 font-medium">Backend Status</div>
                        <div className="flex items-center gap-2">
                            <span className={`w-2 h-2 rounded-full ${statusColor} animate-pulse shadow-[0_0_8px_rgba(34,197,94,0.4)]`}></span>
                            <span className="text-xs font-bold text-slate-300">{backendStatus}</span>
                        </div>
                    </div>
                </div>
            </div>
        </aside>
    )
}
