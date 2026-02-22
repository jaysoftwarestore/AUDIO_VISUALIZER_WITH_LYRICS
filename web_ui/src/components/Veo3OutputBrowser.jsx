import React, { useState, useEffect, useRef } from 'react'
import axios from 'axios'
import { Play, Pause, FileJson, Music, Edit2, Save, X } from 'lucide-react'

export default function Veo3OutputBrowser({ datasetName }) {
    const [chunks, setChunks] = useState([])
    const [selectedChunk, setSelectedChunk] = useState(null)
    const [chunkDetails, setChunkDetails] = useState(null)
    const [isPlaying, setIsPlaying] = useState(false)
    const [isEditing, setIsEditing] = useState(false)
    const [editContent, setEditContent] = useState('') // For Prompt editing
    const audioRef = useRef(null)

    useEffect(() => {
        if (datasetName) {
            loadChunks()
        }
    }, [datasetName])

    useEffect(() => {
        if (selectedChunk) {
            loadChunkDetails(selectedChunk)
        }
    }, [selectedChunk])

    const loadChunks = async () => {
        try {
            const res = await axios.get(`/api/veo3/dataset/${datasetName}/chunks`)
            setChunks(res.data)
            if (res.data.length > 0) setSelectedChunk(res.data[0])
        } catch (err) {
            console.error("Failed to load chunks", err)
        }
    }

    const loadChunkDetails = async (chunk) => {
        try {
            const res = await axios.get(`/api/veo3/dataset/${datasetName}/chunk/${chunk.filename}`)
            setChunkDetails(res.data)
            setIsEditing(false)
            setIsPlaying(false)
            if (audioRef.current) {
                const audioName = chunk.filename.replace('.json', '.wav')
                audioRef.current.src = `/outputs/veo_dataset/${datasetName}/${audioName}`
            }
        } catch (err) {
            console.error("Failed to load details", err)
        }
    }

    const togglePlay = () => {
        if (audioRef.current) {
            if (isPlaying) audioRef.current.pause()
            else audioRef.current.play()
            setIsPlaying(!isPlaying)
        }
    }

    const startEditing = () => {
        setEditContent(chunkDetails.visual_prompt.auto_prompt)
        setIsEditing(true)
    }

    const cancelEditing = () => {
        setIsEditing(false)
        setEditContent('')
    }

    const saveEditing = async () => {
        try {
            const newDetails = { ...chunkDetails }
            newDetails.visual_prompt.auto_prompt = editContent

            await axios.put('/api/veo3/chunk/update', {
                dataset_name: datasetName,
                chunk_filename: selectedChunk.filename,
                content: newDetails
            })

            setChunkDetails(newDetails)
            setIsEditing(false)
            // Optionally update the list if prompt snippet changed
            loadChunks()
        } catch (err) {
            alert("Failed to save changes: " + err.message)
        }
    }

    return (
        <div className="flex h-[600px] border border-slate-700 rounded-xl overflow-hidden bg-slate-900/50">
            {/* Left List */}
            <div className="w-1/3 border-r border-slate-700 flex flex-col">
                <div className="p-3 bg-slate-800 border-b border-slate-700 font-semibold text-sm uppercase tracking-wider text-slate-400">
                    Generated Chunks
                </div>
                <div className="flex-1 overflow-y-auto">
                    {chunks.map((chunk) => (
                        <button
                            key={chunk.filename}
                            onClick={() => setSelectedChunk(chunk)}
                            className={`w-full text-left p-3 border-b border-slate-800 hover:bg-slate-800/50 transition-colors
                ${selectedChunk?.filename === chunk.filename ? 'bg-blue-600/20 border-l-4 border-l-blue-500' : ''}
              `}
                        >
                            <div className="font-medium text-sm">{chunk.filename}</div>
                            <div className="text-xs text-slate-500 mt-1 truncate">{chunk.visual_prompt}</div>
                        </button>
                    ))}
                </div>
            </div>

            {/* Right Preview */}
            <div className="w-2/3 flex flex-col bg-slate-950">
                {chunkDetails ? (
                    <>
                        {/* Header / Player */}
                        <div className="p-4 border-b border-slate-800 bg-slate-900 flex justify-between items-center">
                            <div>
                                <h3 className="font-bold text-lg">{selectedChunk.filename}</h3>
                                <span className="text-xs text-slate-400 font-mono">
                                    {chunkDetails.metadata.duration.toFixed(2)}s • {chunkDetails.metadata.bpm} BPM
                                </span>
                            </div>
                            <button
                                onClick={togglePlay}
                                className="flex items-center space-x-2 px-4 py-2 bg-blue-600 hover:bg-blue-500 rounded-full text-white transition-colors"
                                title="Play Audio Chunk"
                            >
                                {isPlaying ? <Pause size={18} /> : <Play size={18} />}
                                <span>{isPlaying ? 'Stop' : 'Play'}</span>
                            </button>
                            <audio ref={audioRef} onEnded={() => setIsPlaying(false)} />
                        </div>

                        {/* Content Tabs */}
                        <div className="flex-1 overflow-y-auto p-4 custom-scrollbar">
                            <div className="space-y-6">
                                {/* Visual Prompt */}
                                <div className="p-4 bg-slate-800/30 rounded-lg border border-slate-800">
                                    <div className="flex items-center justify-between mb-2">
                                        <div className="flex items-center space-x-2 text-blue-400 font-medium text-sm">
                                            <Music size={16} />
                                            <span>Visual Prompt</span>
                                        </div>
                                        {!isEditing ? (
                                            <button onClick={startEditing} className="text-slate-400 hover:text-white transition-colors">
                                                <Edit2 size={14} />
                                            </button>
                                        ) : (
                                            <div className="flex space-x-2">
                                                <button onClick={saveEditing} className="text-green-400 hover:text-green-300">
                                                    <Save size={16} />
                                                </button>
                                                <button onClick={cancelEditing} className="text-red-400 hover:text-red-300">
                                                    <X size={16} />
                                                </button>
                                            </div>
                                        )}
                                    </div>

                                    {isEditing ? (
                                        <textarea
                                            className="w-full h-32 bg-slate-900 border border-slate-700 rounded p-2 text-sm text-slate-300 focus:border-blue-500 outline-none"
                                            value={editContent}
                                            onChange={e => setEditContent(e.target.value)}
                                        />
                                    ) : (
                                        <p className="text-slate-300 text-sm leading-relaxed whitespace-pre-wrap">
                                            {chunkDetails.visual_prompt.auto_prompt}
                                        </p>
                                    )}
                                </div>

                                {/* JSON Data */}
                                <div>
                                    <div className="flex items-center space-x-2 mb-2 text-yellow-500 font-medium text-sm">
                                        <FileJson size={16} />
                                        <span>Raw JSON Data</span>
                                    </div>
                                    <pre className="bg-slate-900 p-4 rounded-lg overflow-x-auto text-xs font-mono text-slate-400 border border-slate-800">
                                        {JSON.stringify(chunkDetails, null, 2)}
                                    </pre>
                                </div>
                            </div>
                        </div>
                    </>
                ) : (
                    <div className="flex-1 flex items-center justify-center text-slate-500">
                        Select a chunk to view details
                    </div>
                )}
            </div>
        </div>
    )
}
