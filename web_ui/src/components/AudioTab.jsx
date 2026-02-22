import React, { useState, useRef } from 'react'
import { Upload, Play, Pause, Music } from 'lucide-react'
import axios from 'axios'

export default function AudioTab() {
    const [file, setFile] = useState(null)
    const [isPlaying, setIsPlaying] = useState(false)
    const [progress, setProgress] = useState(0)
    const audioRef = useRef(null)

    const handleFileChange = (e) => {
        if (e.target.files && e.target.files[0]) {
            const selectedFile = e.target.files[0]
            setFile(selectedFile)

            // Upload to backend
            const formData = new FormData()
            formData.append('file', selectedFile)

            axios.post('/api/upload_audio', formData)
                .then(res => console.log('Upload success:', res.data))
                .catch(err => console.error('Upload failed:', err))

            // Also set for local playback preview
            if (audioRef.current) {
                audioRef.current.src = URL.createObjectURL(selectedFile)
            }
        }
    }

    const togglePlay = () => {
        if (audioRef.current) {
            if (isPlaying) audioRef.current.pause()
            else audioRef.current.play()
            setIsPlaying(!isPlaying)
        }
    }

    const handleTimeUpdate = () => {
        if (audioRef.current) {
            const current = audioRef.current.currentTime
            const duration = audioRef.current.duration || 1
            setProgress((current / duration) * 100)
        }
    }

    return (
        <div className="p-8 max-w-4xl mx-auto space-y-8">
            {/* Header */}
            <div className="flex items-center space-x-4 mb-8">
                <div className="p-3 bg-blue-600/20 rounded-lg">
                    <Music size={32} className="text-blue-400" />
                </div>
                <div>
                    <h2 className="text-2xl font-bold">Audio Selection</h2>
                    <p className="text-slate-400">Upload or select an audio track to begin</p>
                </div>
            </div>

            {/* Upload Zone */}
            <div className="border-2 border-dashed border-slate-700 rounded-xl p-12 text-center hover:border-blue-500/50 transition-colors bg-slate-900/50">
                <input
                    type="file"
                    accept="audio/*"
                    onChange={handleFileChange}
                    className="hidden"
                    id="audio-upload"
                />
                <label htmlFor="audio-upload" className="cursor-pointer flex flex-col items-center space-y-4">
                    <div className="p-4 bg-slate-800 rounded-full text-blue-400 group-hover:scale-110 transition-transform">
                        <Upload size={32} />
                    </div>
                    <div>
                        <span className="text-blue-400 font-medium hover:underline">Click to upload</span>
                        <span className="text-slate-400"> or drag and drop</span>
                    </div>
                    <p className="text-xs text-slate-500">MP3, WAV, FLAC supported</p>
                </label>
            </div>

            {/* Active Track Player */}
            {file && (
                <div className="bg-slate-800/50 rounded-xl p-6 border border-slate-700 animate-in fade-in slide-in-from-bottom-4 duration-500">
                    <div className="flex items-center justify-between mb-4">
                        <div>
                            <h3 className="font-semibold text-lg">{file.name}</h3>
                            <p className="text-sm text-slate-400">{(file.size / 1024 / 1024).toFixed(2)} MB</p>
                        </div>
                        <button
                            onClick={togglePlay}
                            className="p-3 bg-blue-600 hover:bg-blue-500 rounded-full text-white transition-colors shadow-lg shadow-blue-900/50"
                        >
                            {isPlaying ? <Pause size={24} fill="currentColor" /> : <Play size={24} fill="currentColor" className="ml-1" />}
                        </button>
                    </div>

                    {/* Progress Bar */}
                    <div className="h-2 bg-slate-700 rounded-full overflow-hidden">
                        <div
                            className="h-full bg-blue-500 transition-all duration-100 ease-linear"
                            style={{ width: `${progress}%` }}
                        />
                    </div>

                    <audio
                        ref={audioRef}
                        onTimeUpdate={handleTimeUpdate}
                        onEnded={() => setIsPlaying(false)}
                        className="hidden"
                    />
                </div>
            )}
        </div>
    )
}
