import { BookOpenCheck, CheckCircle2, CircleAlert, Play, RotateCcw } from 'lucide-react'
import { useCallback, useEffect, useMemo, useState } from 'react'

import { InsetPanel, StatGrid, StatTile } from '@/components/layout/workspace-panels'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { SelectField } from '@/components/ui/select-field'
import {
  answerLearning,
  loadLearningCatalog,
  loadLearningLesson,
  loadLearningProgress,
  resumeLearning,
  startLearning,
  type LearningCatalog,
  type LearningCourse,
  type LearningFeedback,
  type LearningLesson,
  type LearningProgress,
  type LearningSessionView,
} from '@/lib/backend/interactive-chat'
import { useI18n } from '@/lib/i18n/i18n-provider'
import { formatMessage } from '@/lib/i18n/translations'

function errorMessage(error: { message: string } | null): string {
  return error?.message ?? ''
}

function LineList({ lines, empty }: { lines: readonly string[]; empty: string }) {
  if (lines.length === 0) return <p className="text-sm text-muted-foreground">{empty}</p>
  return (
    <ul className="space-y-2 text-sm leading-6">
      {lines.map((line, index) => (
        <li key={`${index}-${line}`} className="rounded-md border border-border-subtle bg-surface px-3 py-2">
          {line}
        </li>
      ))}
    </ul>
  )
}

function LessonCard({ lesson, language }: { lesson: LearningLesson; language: 'en' | 'ar' }) {
  const { t } = useI18n()
  const title = language === 'ar' ? lesson.course.title_ar : lesson.course.title
  const category = language === 'ar' ? lesson.course.category_ar : lesson.course.category
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardDescription>{category}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-5">
        <InsetPanel title={t('learning.activity.objectives')}>
          <ul className="flex flex-wrap gap-2">
            {lesson.objectives.map((objective) => (
              <li key={objective.label}>
                <Badge variant="secondary">
                  {language === 'ar' ? objective.label_ar : objective.label}
                </Badge>
              </li>
            ))}
          </ul>
        </InsetPanel>
        {lesson.sections.map((section) => (
          <InsetPanel key={section.key} title={section.title}>
            <ul className="space-y-2 text-sm leading-6">
              {section.lines.map((line) => (
                <li key={line.text} className="rounded-md border border-border-subtle bg-surface px-3 py-2">
                  {language === 'ar' ? line.text_ar : line.text}
                </li>
              ))}
            </ul>
          </InsetPanel>
        ))}
        {lesson.references.length > 0 ? (
          <div className="space-y-3">
            <p className="text-sm font-medium">{t('learning.activity.references')}</p>
            {lesson.references.map((reference) => (
              <InsetPanel
                key={reference.key}
                title={language === 'ar' ? reference.title_ar : reference.title}
              >
                <p className="text-sm leading-6">{reference.definition}</p>
                {reference.formulas.length > 0 ? (
                  <div className="mt-3">
                    <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                      {t('learning.activity.formulas')}
                    </p>
                    <LineList lines={reference.formulas} empty={t('learning.activity.empty')} />
                  </div>
                ) : null}
                {reference.procedures.length > 0 ? (
                  <div className="mt-3">
                    <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                      {t('learning.activity.procedures')}
                    </p>
                    <LineList lines={reference.procedures} empty={t('learning.activity.empty')} />
                  </div>
                ) : null}
                {reference.standards.length > 0 ? (
                  <div className="mt-3">
                    <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                      {t('learning.activity.standards')}
                    </p>
                    <LineList lines={reference.standards} empty={t('learning.activity.empty')} />
                  </div>
                ) : null}
              </InsetPanel>
            ))}
          </div>
        ) : null}
      </CardContent>
    </Card>
  )
}

function FeedbackCard({
  feedback,
  language,
  completed,
  session,
  onNext,
  onRestart,
}: {
  feedback: LearningFeedback
  language: 'en' | 'ar'
  completed: boolean
  session: LearningSessionView
  onNext: () => void
  onRestart: () => void
}) {
  const { t } = useI18n()
  return (
    <InsetPanel
      tone={feedback.correct ? 'success' : 'warning'}
      icon={feedback.correct ? CheckCircle2 : CircleAlert}
      title={t(feedback.correct ? 'learning.activity.correct' : 'learning.activity.incorrect')}
    >
      <p className="text-sm leading-6">
        {language === 'ar' ? feedback.explanation_ar : feedback.explanation}
      </p>
      <p className="mt-2 text-xs text-muted-foreground">
        {formatMessage(t('learning.activity.expected'), { value: feedback.expected })}
      </p>
      <p className="mt-1 text-xs text-muted-foreground">{feedback.citation}</p>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <Badge variant="outline">
          {formatMessage(t('learning.activity.progress'), {
            answered: session.answered,
            total: session.total,
          })}
        </Badge>
        <Badge variant="secondary">
          {formatMessage(t('learning.activity.score'), {
            score: session.score,
            percent: session.percent,
          })}
        </Badge>
        {completed ? (
          <Button variant="secondary" onClick={onRestart}>
            <RotateCcw className="size-4" />
            {t('learning.activity.restart')}
          </Button>
        ) : (
          <Button onClick={onNext}>{t('learning.activity.next')}</Button>
        )}
      </div>
    </InsetPanel>
  )
}

function SessionCard({
  session,
  language,
  selectedOption,
  onSelect,
  onSubmit,
  busy,
  onRestart,
}: {
  session: LearningSessionView
  language: 'en' | 'ar'
  selectedOption: string
  onSelect: (value: string) => void
  onSubmit: () => void
  busy: boolean
  onRestart: () => void
}) {
  const { t } = useI18n()
  const exercise = session.exercise
  if (session.status === 'completed' || exercise === null) {
    return (
      <InsetPanel tone="success" icon={CheckCircle2} title={t('learning.activity.completed')}>
        <StatGrid columns={3}>
          <StatTile label={t('learning.activity.score')} value={`${session.score}/${session.total}`} />
          <StatTile label={t('learning.activity.percent')} value={`${session.percent}%`} />
          <StatTile label={t('learning.activity.status')} value={t('learning.activity.completedStatus')} />
        </StatGrid>
        <div className="mt-3">
          <Button variant="secondary" onClick={onRestart}>
            <RotateCcw className="size-4" />
            {t('learning.activity.restart')}
          </Button>
        </div>
      </InsetPanel>
    )
  }
  return (
    <Card>
      <CardHeader>
        <CardTitle>{language === 'ar' ? exercise.prompt_ar : exercise.prompt}</CardTitle>
        <CardDescription>
          {formatMessage(t('learning.activity.progress'), {
            answered: session.answered,
            total: session.total,
          })}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <fieldset className="space-y-2">
          <legend className="sr-only">{t('learning.activity.choose')}</legend>
          {exercise.options.map((option) => (
            <label
              key={option.id}
              className="flex cursor-pointer items-center gap-3 rounded-lg border border-border-subtle bg-surface px-3 py-2 text-sm"
            >
              <input
                type="radio"
                name="learning-option"
                value={option.id}
                checked={selectedOption === option.id}
                onChange={() => onSelect(option.id)}
                className="size-4"
              />
              <span>{option.label}</span>
            </label>
          ))}
        </fieldset>
        <div className="flex flex-wrap items-center gap-2">
          <Button onClick={onSubmit} disabled={!selectedOption || busy}>
            {t('learning.activity.submit')}
          </Button>
          <Badge variant="outline">{exercise.citation}</Badge>
        </div>
      </CardContent>
    </Card>
  )
}

export function LearningActivityPanel() {
  const { t, locale } = useI18n()
  const language = locale === 'ar' ? 'ar' : 'en'
  const [catalog, setCatalog] = useState<LearningCatalog | null>(null)
  const [progress, setProgress] = useState<LearningProgress | null>(null)
  const [courseKey, setCourseKey] = useState('')
  const [lesson, setLesson] = useState<LearningLesson | null>(null)
  const [session, setSession] = useState<LearningSessionView | null>(null)
  const [selectedOption, setSelectedOption] = useState('')
  const [feedbackVisible, setFeedbackVisible] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const courses = useMemo(() => catalog?.courses ?? [], [catalog])
  const selectedCourse = useMemo<LearningCourse | null>(
    () => courses.find((course) => course.key === courseKey) ?? null,
    [courseKey, courses],
  )

  const refreshProgress = useCallback(async () => {
    const result = await loadLearningProgress()
    if (result.state === 'success' && result.result) setProgress(result.result)
  }, [])

  useEffect(() => {
    let active = true
    void (async () => {
      const result = await loadLearningCatalog()
      if (!active) return
      if (result.state === 'success' && result.result) {
        setCatalog(result.result)
        setCourseKey((current) => current || result.result?.courses[0]?.key || '')
      } else {
        setError(errorMessage(result.error))
      }
      const progressResult = await loadLearningProgress()
      if (active && progressResult.state === 'success' && progressResult.result) {
        setProgress(progressResult.result)
      }
    })()
    return () => {
      active = false
    }
  }, [])

  const openLesson = async (key: string) => {
    setBusy(true)
    setError('')
    setNotice('')
    const result = await loadLearningLesson(key, language)
    setBusy(false)
    if (result.state === 'success' && result.result) {
      setLesson(result.result)
      setSession(null)
      setSelectedOption('')
      setFeedbackVisible(false)
    } else {
      setError(errorMessage(result.error))
    }
  }

  const startActivity = async () => {
    if (!selectedCourse) return
    setBusy(true)
    setError('')
    setNotice('')
    const result = await startLearning(selectedCourse.key, language)
    setBusy(false)
    if (result.state === 'success' && result.result) {
      setSession(result.result)
      setSelectedOption('')
      setFeedbackVisible(false)
      await refreshProgress()
    } else {
      setError(errorMessage(result.error))
    }
  }

  const submitAnswer = async () => {
    if (!session?.exercise || !selectedOption) return
    setBusy(true)
    setError('')
    const result = await answerLearning(session.session_id, session.exercise.id, selectedOption)
    setBusy(false)
    if (result.state === 'success' && result.result) {
      setSession(result.result)
      setSelectedOption('')
      setFeedbackVisible(true)
      await refreshProgress()
    } else {
      setError(errorMessage(result.error))
    }
  }

  const resume = async (sessionId: string) => {
    setBusy(true)
    setError('')
    setNotice('')
    const result = await resumeLearning(sessionId)
    setBusy(false)
    if (result.state === 'success' && result.result) {
      setSession(result.result)
      setCourseKey(result.result.course_key)
      setSelectedOption('')
      setFeedbackVisible(false)
      setNotice(t('learning.activity.resumed'))
      void openLesson(result.result.course_key)
    } else {
      setError(errorMessage(result.error))
    }
  }

  const restart = () => {
    if (selectedCourse) void startActivity()
  }

  const currentSession = session

  return (
    <div className="space-y-5" data-slot="learning-activity">
      <InsetPanel title={t('learning.activity.title')} icon={BookOpenCheck}>
        <p className="text-sm leading-6 text-muted-foreground">{t('learning.activity.description')}</p>
        {catalog ? (
          <div className="mt-3 flex flex-wrap gap-2">
            <Badge variant="secondary">
              {formatMessage(t('learning.activity.courses'), { count: catalog.summary.courses })}
            </Badge>
            <Badge variant="outline">
              {formatMessage(t('learning.activity.exercises'), { count: catalog.summary.exercises })}
            </Badge>
            <Badge variant="outline">
              {formatMessage(t('learning.activity.programs'), { count: catalog.summary.programs })}
            </Badge>
          </div>
        ) : null}
      </InsetPanel>

      {error ? (
        <InsetPanel tone="warning" icon={CircleAlert} title={t('learning.activity.unavailable')}>
          <p className="text-sm text-muted-foreground">{error}</p>
        </InsetPanel>
      ) : null}
      {notice ? <p className="text-sm text-success">{notice}</p> : null}

      {catalog ? (
        <Card>
          <CardHeader>
            <CardTitle>{t('learning.activity.chooseCourse')}</CardTitle>
            <CardDescription>{t('learning.activity.chooseCourseDescription')}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <label className="grid gap-1.5 text-sm">
              <span className="font-medium">{t('learning.activity.course')}</span>
              <SelectField
                value={courseKey}
                onChange={(event) => setCourseKey(event.target.value)}
                aria-label={t('learning.activity.course')}
              >
                {courses.map((course) => (
                  <option key={course.key} value={course.key}>
                    {language === 'ar' ? course.title_ar : course.title} · {course.category}
                  </option>
                ))}
              </SelectField>
            </label>
            <div className="flex flex-wrap items-center gap-2">
              <Button disabled={!selectedCourse || busy} onClick={() => selectedCourse && void openLesson(selectedCourse.key)}>
                <BookOpenCheck className="size-4" />
                {t('learning.activity.openLesson')}
              </Button>
              <Button variant="secondary" disabled={!selectedCourse || busy} onClick={() => void startActivity()}>
                <Play className="size-4" />
                {t('learning.activity.start')}
              </Button>
              {selectedCourse ? (
                <span className="text-xs text-muted-foreground">
                  {formatMessage(t('learning.activity.courseMeta'), {
                    concepts: selectedCourse.concept_count,
                    relations: selectedCourse.relation_count,
                    exercises: selectedCourse.exercise_count,
                  })}
                </span>
              ) : null}
            </div>
          </CardContent>
        </Card>
      ) : (
        <p className="text-sm text-muted-foreground">{t('learning.activity.loading')}</p>
      )}

      {currentSession && currentSession.feedback && feedbackVisible ? (
        <FeedbackCard
          feedback={currentSession.feedback}
          language={language}
          completed={currentSession.status === 'completed'}
          session={currentSession}
          onNext={() => setFeedbackVisible(false)}
          onRestart={restart}
        />
      ) : null}

      {currentSession ? (
        <SessionCard
          session={currentSession}
          language={language}
          selectedOption={selectedOption}
          onSelect={setSelectedOption}
          onSubmit={() => void submitAnswer()}
          busy={busy}
          onRestart={restart}
        />
      ) : null}

      {lesson ? <LessonCard lesson={lesson} language={language} /> : null}

      {progress ? (
        <Card>
          <CardHeader>
            <CardTitle>{t('learning.activity.sessions')}</CardTitle>
            <CardDescription>
              {formatMessage(t('learning.activity.average'), {
                percent: progress.summary.average_percent,
                completed: progress.summary.completed,
              })}
            </CardDescription>
          </CardHeader>
          <CardContent>
            {progress.sessions.length === 0 ? (
              <p className="text-sm text-muted-foreground">{t('learning.activity.noSessions')}</p>
            ) : (
              <ul className="space-y-2">
                {progress.sessions.map((item) => (
                  <li
                    key={item.session_id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border-subtle bg-surface px-3 py-2 text-sm"
                  >
                    <span>
                      {item.course_title} · {item.score}/{item.total} · {item.percent}%
                    </span>
                    <span className="flex items-center gap-2">
                      <Badge variant={item.status === 'completed' ? 'success' : 'secondary'}>
                        {t(item.status === 'completed' ? 'learning.activity.completedStatus' : 'learning.activity.active')}
                      </Badge>
                      {item.status === 'active' ? (
                        <Button size="sm" variant="outline" disabled={busy} onClick={() => void resume(item.session_id)}>
                          {t('learning.activity.resume')}
                        </Button>
                      ) : null}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      ) : null}
    </div>
  )
}


