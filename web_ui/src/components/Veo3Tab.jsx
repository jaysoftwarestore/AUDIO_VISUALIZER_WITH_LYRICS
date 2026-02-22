import React, { useState, useEffect } from 'react'
import axios from 'axios'
import { Rocket, History, Trash2, RefreshCw } from 'lucide-react'
import Veo3OutputBrowser from './Veo3OutputBrowser'

export default function Veo3Tab() {
    const [datasets, setDatasets] = useState([])
    const [selectedDataset, setSelectedDataset] = useState('')
    const [isGenerating, setIsGenerating] = useState(false)
    const [jobId, setJobId] = useState(null)
    const [status, setStatus] = useState('Idle')

    // Form State
    const [config, setConfig] = useState({
        audio_filename: '',
        segment_length: 8,
        fps: 30,
        whisper_model: 'base',
        use_llm: true
    })

    useEffect(() => {
        loadDatasets()
        checkCurrentAudio()
    }, [])

    // Poll for job status
    useEffect(() => {
        let interval
        if (jobId && isGenerating) {
            interval = setInterval(checkJobStatus, 2000)
        }
        return () => clearInterval(interval)
    }, [jobId, isGenerating])

    const checkCurrentAudio = async () => {
        try {
            const res = await axios.get('/api/audio/status')
            if (res.data.filename) {
                setConfig(prev => ({ ...prev, audio_filename: res.data.filename }))
            }
        } catch (err) {
            console.error("Failed to check audio status", err)
        }
    }

    const loadDatasets = async () => {
        try {
            const res = await axios.get('/api/veo3/datasets')
            setDatasets(res.data)
            // Preserving selection if it still exists, else selecting first
            if (res.data.length > 0) {
                const exists = res.data.find(d => d.name === selectedDataset)
                if (!selectedDataset || !exists) {
                    setSelectedDataset(res.data[0].name)
                }
            } else {
                setSelectedDataset('')
            }
        } catch (err) {
            console.error("Failed to load datasets", err)
        }
    }

    const deleteDataset = async () => {
        if (!selectedDataset || !confirm(`Delete dataset "${selectedDataset}"?`)) return

        try {
            await axios.delete(`/api/veo3/dataset/${selectedDataset}`)
            setSelectedDataset('')
            loadDatasets()
        } catch (err) {
            alert("Failed to delete: " + err.message)
        }
    }

    const checkJobStatus = async () => {
        try {
            const res = await axios.get(`/api/veo3/status/${jobId}`)
            const jobStatus = res.data.status
            if (jobStatus === 'completed') {
                setIsGenerating(false)
                setStatus('Generation Complete!')
                loadDatasets() // Refresh list
                // Select the new one
                const pathParts = res.data.output_folder.split(/[\\/]/)
                const newName = pathParts[pathParts.length - 1] || pathParts[pathParts.length - 2]
                setSelectedDataset(newName)
            } else if (jobStatus === 'failed') {
                setIsGenerating(false)
                setStatus(`Failed: ${res.data.error}`)
            } else {
                setStatus(`Processing... (${jobStatus})`)
            }
        } catch (err) {
            console.error("Status check failed", err)
        }
    }

    const handleGenerate = async () => {
        try {
            if (!config.audio_filename) {
                alert("Please upload an audio file first or enter filename manually.")
                setIsGenerating(false)
                return
            }

            setIsGenerating(true)
            setStatus('Starting...')

            const res = await axios.post('/api/veo3/generate', config)
            setJobId(res.data.job_id)

        } catch (err) {
            setIsGenerating(false)
            setStatus('Failed to start')
            console.error(err)
        }
    }

    return (
        <div className="p-6 max-w-6xl mx-auto space-y-6">
            <div className="flex flex-col md:flex-row gap-6">

                {/* Left: Configuration */}
                <div className="w-full md:w-1/3 space-y-4">
                    <div className="p-6 bg-slate-900 rounded-xl border border-slate-800">
                        <h2 className="text-lg font-bold mb-4 flex items-center gap-2">
                            <Rocket size={20} className="text-purple-500" />
                            Generator Settings
                        </h2>

                        <div className="space-y-4">
                            <div>
                                <label className="block text-xs font-medium text-slate-400 mb-1">Audio Filename</label>
                                <input
                                    type="text"
                                    className="w-full bg-slate-800 border-slate-700 rounded p-2 text-sm text-slate-300"
                                    value={config.audio_filename}
                                    onChange={e => setConfig({ ...config, audio_filename: e.target.value })}
                                    placeholder="Upload via Audio Tab first"
                                />
                            </div>

                            <div className="grid grid-cols-2 gap-4">
                                <div>
                                    <label className="block text-xs font-medium text-slate-400 mb-1">Segment (s)</label>
                                    <input
                                        type="number"
                                        className="w-full bg-slate-800 border-slate-700 rounded p-2 text-sm"
                                        value={config.segment_length}
                                        onChange={e => setConfig({ ...config, segment_length: parseFloat(e.target.value) })}
                                    />
                                </div>
                                <div>
                                    <label className="block text-xs font-medium text-slate-400 mb-1">FPS</label>
                                    <input
                                        type="number"
                                        className="w-full bg-slate-800 border-slate-700 rounded p-2 text-sm"
                                        value={config.fps}
                                        onChange={e => setConfig({ ...config, fps: parseInt(e.target.value) })}
                                    />
                                </div>
                            </div>

                            <div className="flex items-center space-x-2 mt-2">
                                <input
                                    type="checkbox"
                                    checked={config.use_llm}
                                    onChange={e => setConfig({ ...config, use_llm: e.target.checked })}
                                    className="rounded bg-slate-800 border-slate-700 text-purple-600"
                                />
                                <span className="text-sm">Use LLM for Visual Prompts</span>
                            </div>

                            <button
                                onClick={handleGenerate}
                                disabled={isGenerating}
                                className={`w-full py-3 rounded-lg font-bold text-white transition-all
                  ${isGenerating
                                        ? 'bg-slate-700 cursor-not-allowed'
                                        : 'bg-gradient-to-r from-blue-600 to-purple-600 hover:shadow-lg hover:shadow-purple-900/40'}
                `}
                            >
                                {isGenerating ? 'Processing...' : 'Generate Dataset'}
                            </button>

                            <div className="text-center text-xs font-mono text-slate-500">
                                Status: <span className={isGenerating ? 'text-yellow-500' : 'text-slate-300'}>{status}</span>
                            </div>
                        </div>
                    </div>

                    {/* History Panel */}
                    <div className="p-4 bg-slate-900 rounded-xl border border-slate-800">
                        <div className="flex items-center justify-between mb-3">
                            <h3 className="text-sm font-bold flex items-center gap-2 text-slate-400">
                                <History size={16} /> History
                            </h3>
                            <button onClick={loadDatasets} className="text-slate-500 hover:text-white transition-colors" title="Refresh List">
                                <RefreshCw size={14} />
                            </button>
                        </div>

                        <div className="flex gap-2">
                            <select
                                className="flex-1 bg-slate-800 border-slate-700 rounded p-2 text-sm text-white"
                                value={selectedDataset}
                                onChange={e => setSelectedDataset(e.target.value)}
                            >
                                <option value="">-- Select Dataset --</option>
                                {datasets.map(d => (
                                    <option key={d.name} value={d.name}>{d.name}</option>
                                ))}
                            </select>

                            <button
                                onClick={deleteDataset}
                                disabled={!selectedDataset}
                                className="p-2 bg-red-900/50 text-red-400 rounded hover:bg-red-800 transition-colors disabled:opacity-50"
                                title="Delete Dataset"
                            >
                                <Trash2 size={18} />
                            </button>
                        </div>
                    </div>
                </div>

                {/* Right: Output Browser */}
                <div className="w-full md:w-2/3">
                    <div className="flex justify-between items-center mb-4">
                        <h2 className="text-lg font-bold">Dataset Browser</h2>
                    </div>

                    {selectedDataset ? (
                        <Veo3OutputBrowser datasetName={selectedDataset} />
                    ) : (
                        <div className="h-64 flex items-center justify-center bg-slate-900/50 border border-slate-800 rounded-xl text-slate-500">
                            Select or Generate a Dataset
                        </div>
                    )}
                </div>
            </div>
        </div>
    )
}
