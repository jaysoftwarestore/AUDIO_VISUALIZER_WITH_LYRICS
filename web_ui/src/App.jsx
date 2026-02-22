import React, { useState, useEffect } from 'react'
import axios from 'axios'
import Sidebar from './components/Sidebar'
import AudioTab from './components/AudioTab'
import Veo3Tab from './components/Veo3Tab'

// Placeholder components for other tabs
const LyricsTab = () => <div className="p-6">Lyrics Tab Content (Coming Soon)</div>
const VisualizerTab = () => <div className="p-6">Visualizer Tab Content (Coming Soon)</div>
const AIVideoTab = () => <div className="p-6">AI Video Tab Content (Coming Soon)</div>
const SyncTab = () => <div className="p-6">Lyrics Sync Tab Content (Coming Soon)</div>

function App() {
    const [activeTab, setActiveTab] = useState('audio')
    const [backendStatus, setBackendStatus] = useState('Connecting...')

    useEffect(() => {
        const checkStatus = async () => {
            try {
                const res = await axios.get('/api/')
                setBackendStatus(res.data.status === 'online' ? 'Online' : 'Error')
            } catch (err) {
                setBackendStatus('Offline')
            }
        }

        checkStatus()
        const interval = setInterval(checkStatus, 5000)
        return () => clearInterval(interval)
    }, [])

    const renderContent = () => {
        switch (activeTab) {
            case 'audio': return <AudioTab />
            case 'lyrics': return <LyricsTab />
            case 'visualizer': return <VisualizerTab />
            case 'ai_video': return <AIVideoTab />
            case 'veo3': return <Veo3Tab />
            case 'sync': return <SyncTab />
            default: return <AudioTab />
        }
    }

    return (
        <div className="flex h-screen bg-slate-950 text-slate-100 overflow-hidden font-sans">
            {/* Sidebar Navigation */}
            <Sidebar
                activeTab={activeTab}
                setActiveTab={setActiveTab}
                backendStatus={backendStatus}
            />

            {/* Main Content Area */}
            <main className="flex-1 overflow-auto bg-slate-900 m-2 rounded-xl border border-slate-800 shadow-xl">
                <header className="px-6 py-4 border-b border-slate-800 flex justify-between items-center bg-slate-900/50 backdrop-blur sticky top-0 z-10">
                    <h2 className="text-xl font-semibold capitalize text-transparent bg-clip-text bg-gradient-to-r from-blue-400 to-purple-500">
                        {activeTab.replace('_', ' ')} Module
                    </h2>
                    <div className="text-xs text-slate-500">v2.0.0</div>
                </header>

                <div className="relative">
                    {renderContent()}
                </div>
            </main>
        </div>
    )
}

export default App
