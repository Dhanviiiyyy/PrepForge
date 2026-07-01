// frontend/app/dashboard/page.tsx
'use client'

import { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { supabase } from '@/lib/supabase'

export default function DashboardPage() {
  const router = useRouter()
  const [file, setFile] = useState<File | null>(null)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    supabase.auth.getSession().then(({ data }) => {
      if (!data.session) router.push('/')
    })
  }, [router])

  async function handleUpload() {
    if (!file) return
    setError('')
    setUploading(true)

    const { data: { session } } = await supabase.auth.getSession()
    if (!session) { router.push('/'); return }

    const formData = new FormData()
    formData.append('file', file)

    const response = await fetch(
      `${process.env.NEXT_PUBLIC_API_URL}/api/v1/resumes/upload`,
      {
        method: 'POST',
        headers: { Authorization: `Bearer ${session.access_token}` },
        body: formData,
      }
    )

    setUploading(false)

    if (!response.ok) {
      const err = await response.json()
      setError(err.detail || 'Upload failed.')
      return
    }

    const resume = await response.json()

    // Find first resume with projects
    const projects = resume.projects || []
    if (projects.length === 0) {
      setError('No projects found in your resume. Make sure your resume lists projects clearly.')
      return
    }

    // Store resume data for grilling page
    sessionStorage.setItem('resume', JSON.stringify(resume))
    sessionStorage.setItem('resumeId', resume.id || '')

    router.push('/grilling')
  }

  async function handleSignOut() {
    await supabase.auth.signOut()
    router.push('/')
  }

  return (
    <main className="min-h-screen bg-gray-950 px-4 py-12">
      <div className="max-w-xl mx-auto">
        <div className="flex items-center justify-between mb-10">
          <div>
            <h1 className="text-2xl font-bold text-white">PrepForge</h1>
            <p className="text-gray-400 text-sm mt-1">Upload your resume to start a grilling session</p>
          </div>
          <button
            onClick={handleSignOut}
            className="text-sm text-gray-500 hover:text-gray-300 transition-colors"
          >
            Sign out
          </button>
        </div>

        <div className="bg-gray-900 rounded-2xl p-8 border border-gray-800">
          <h2 className="text-white font-semibold mb-6">Upload Resume</h2>

          <div
            className="border-2 border-dashed border-gray-700 rounded-xl p-8 text-center cursor-pointer hover:border-blue-500 transition-colors"
            onClick={() => document.getElementById('fileInput')?.click()}
          >
            <input
              id="fileInput"
              type="file"
              accept=".pdf"
              className="hidden"
              onChange={e => setFile(e.target.files?.[0] || null)}
            />
            {file ? (
              <div>
                <p className="text-white font-medium">{file.name}</p>
                <p className="text-gray-400 text-sm mt-1">
                  {(file.size / 1024).toFixed(0)} KB — click to change
                </p>
              </div>
            ) : (
              <div>
                <p className="text-gray-300 font-medium">Click to select a PDF</p>
                <p className="text-gray-500 text-sm mt-1">Max 10MB</p>
              </div>
            )}
          </div>

          {error && (
            <p className="text-red-400 text-sm mt-4">{error}</p>
          )}

          <button
            onClick={handleUpload}
            disabled={!file || uploading}
            className="w-full mt-6 bg-blue-600 hover:bg-blue-700 disabled:opacity-40 text-white font-medium py-3 rounded-lg text-sm transition-colors"
          >
            {uploading ? 'Uploading & extracting...' : 'Upload & Start Grilling'}
          </button>
        </div>
      </div>
    </main>
  )
}