// frontend/app/grilling/page.tsx
'use client'

import { useState, useEffect, useRef } from 'react'
import { useRouter } from 'next/navigation'
import { supabase } from '@/lib/supabase'

interface Question {
  question: string
  focus_area: string
}

interface QuestionFeedback {
  question: string
  user_answer: string
  what_a_good_answer_includes: string
  assessment: string
}

interface Feedback {
  question_feedback: QuestionFeedback[]
  overall_summary: string
}

export default function GrillingPage() {
  const router = useRouter()
  const [questions, setQuestions] = useState<Question[]>([])
  const [answers, setAnswers] = useState<string[]>([])
  const [projectTitle, setProjectTitle] = useState('')
  const [sessionId, setSessionId] = useState('')
  const [feedback, setFeedback] = useState<Feedback | null>(null)
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  // React may run this effect twice (Strict Mode in dev). Starting a session
  // twice costs two LLM calls and swaps in a second set of questions after
  // the first has rendered, so only start it once per page load.
  const sessionStarted = useRef(false)

  useEffect(() => {
    if (sessionStarted.current) return
    sessionStarted.current = true

    async function startSession() {
      const { data: { session } } = await supabase.auth.getSession()
      if (!session) { router.push('/'); return }

      const resumeRaw = sessionStorage.getItem('resume')
      const resumeId = sessionStorage.getItem('resumeId')

      if (!resumeRaw || !resumeId) {
        router.push('/dashboard')
        return
      }

      const resume = JSON.parse(resumeRaw)
      const projects = resume.projects || []

      if (projects.length === 0) {
        router.push('/dashboard')
        return
      }

      const response = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL}/api/v1/grilling/start?resume_id=${resumeId}&project_index=0`,
        {
          method: 'POST',
          headers: { Authorization: `Bearer ${session.access_token}` },
        }
      )

      if (!response.ok) {
        const err = await response.json()
        setError(err.detail || 'Failed to start session.')
        setLoading(false)
        return
      }

      const data = await response.json()
      setSessionId(data.session_id)
      setProjectTitle(data.project_title)
      setQuestions(data.questions)
      setAnswers(new Array(data.questions.length).fill(''))
      setLoading(false)
    }

    startSession()
  }, [router])

  async function handleSubmit() {
    if (answers.some(a => a.trim() === '')) {
      setError('Please answer all questions before submitting.')
      return
    }

    setError('')
    setSubmitting(true)

    const { data: { session } } = await supabase.auth.getSession()
    if (!session) { router.push('/'); return }

    const response = await fetch(
      `${process.env.NEXT_PUBLIC_API_URL}/api/v1/grilling/${sessionId}/submit`,
      {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${session.access_token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ answers }),
      }
    )

    setSubmitting(false)

    if (!response.ok) {
      const err = await response.json()
      setError(err.detail || 'Submission failed.')
      return
    }

    const data = await response.json()
    setFeedback(data.feedback)
  }

  if (loading) {
    return (
      <main className="min-h-screen bg-gray-950 flex items-center justify-center">
        <div className="text-center">
          <div className="w-8 h-8 border-2 border-blue-500 border-t-transparent rounded-full animate-spin mx-auto mb-4" />
          <p className="text-gray-400 text-sm">Generating questions...</p>
        </div>
      </main>
    )
  }

  if (feedback) {
    return (
      <main className="min-h-screen bg-gray-950 px-4 py-12">
        <div className="max-w-3xl mx-auto">
          <div className="flex items-center justify-between mb-10">
            <div>
              <h1 className="text-2xl font-bold text-white">PrepForge</h1>
              <p className="text-gray-400 text-sm mt-1">Feedback on: {projectTitle}</p>
            </div>
            <button
              onClick={() => router.push('/dashboard')}
              className="text-sm text-blue-400 hover:underline"
            >
              Try another project →
            </button>
          </div>

          <div className="bg-blue-950 border border-blue-800 rounded-2xl p-6 mb-8">
            <h2 className="text-blue-300 font-semibold text-sm uppercase tracking-wide mb-2">
              Overall Assessment
            </h2>
            <p className="text-white leading-relaxed">{feedback.overall_summary}</p>
          </div>

          <div className="space-y-6">
            {feedback.question_feedback.map((qf, i) => (
              <div key={i} className="bg-gray-900 rounded-2xl p-6 border border-gray-800">
                <div className="flex items-start gap-3 mb-4">
                  <span className="bg-gray-800 text-gray-400 text-xs font-mono px-2 py-1 rounded mt-0.5">
                    Q{i + 1}
                  </span>
                  <p className="text-white font-medium leading-snug">{qf.question}</p>
                </div>

                <div className="space-y-3 pl-9">
                  <div>
                    <p className="text-xs text-gray-500 uppercase tracking-wide mb-1">Your answer</p>
                    <p className="text-gray-300 text-sm leading-relaxed">{qf.user_answer}</p>
                  </div>

                  <div className="border-t border-gray-800 pt-3">
                    <p className="text-xs text-green-500 uppercase tracking-wide mb-1">
                      What a good answer includes
                    </p>
                    <p className="text-gray-300 text-sm leading-relaxed">
                      {qf.what_a_good_answer_includes}
                    </p>
                  </div>

                  <div className="bg-gray-800 rounded-lg px-4 py-3">
                    <p className="text-xs text-yellow-500 uppercase tracking-wide mb-1">Assessment</p>
                    <p className="text-gray-200 text-sm">{qf.assessment}</p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </main>
    )
  }

  return (
    <main className="min-h-screen bg-gray-950 px-4 py-12">
      <div className="max-w-3xl mx-auto">
        <div className="flex items-center justify-between mb-10">
          <div>
            <h1 className="text-2xl font-bold text-white">PrepForge</h1>
            <p className="text-gray-400 text-sm mt-1">
              Project grilling: <span className="text-white">{projectTitle}</span>
            </p>
          </div>
          <span className="text-xs text-gray-500">Answer all 5 questions honestly</span>
        </div>

        <div className="space-y-8">
          {questions.map((q, i) => (
            <div key={i} className="bg-gray-900 rounded-2xl p-6 border border-gray-800">
              <div className="flex items-start gap-3 mb-4">
                <span className="bg-blue-900 text-blue-300 text-xs font-mono px-2 py-1 rounded mt-0.5">
                  {q.focus_area}
                </span>
              </div>
              <p className="text-white font-medium mb-4 leading-snug">{q.question}</p>
              <textarea
                value={answers[i]}
                onChange={e => {
                  const updated = [...answers]
                  updated[i] = e.target.value
                  setAnswers(updated)
                }}
                placeholder="Type your answer here..."
                rows={4}
                className="w-full bg-gray-800 text-gray-200 rounded-lg px-4 py-3 text-sm border border-gray-700 focus:outline-none focus:border-blue-500 resize-none placeholder-gray-600"
              />
            </div>
          ))}
        </div>

        {error && <p className="text-red-400 text-sm mt-6">{error}</p>}

        <button
          onClick={handleSubmit}
          disabled={submitting}
          className="w-full mt-8 bg-blue-600 hover:bg-blue-700 disabled:opacity-40 text-white font-medium py-4 rounded-xl text-sm transition-colors"
        >
          {submitting ? 'Evaluating your answers...' : 'Submit for Feedback'}
        </button>
      </div>
    </main>
  )
}