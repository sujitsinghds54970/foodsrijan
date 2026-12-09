import { useCallback, useEffect, useMemo, useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import {
  FiAward,
  FiArrowRight,
  FiBookOpen,
  FiCalendar,
  FiCheck,
  FiClock,
  FiMapPin,
  FiRefreshCw,
  FiTarget,
} from 'react-icons/fi';
import { apiErrorMessage } from '../../../services/companyManagementApi';
import { staffApi, staffRoleLabel } from '../../../services/staffApi';
import { LoadingBlock } from '../shared/staffShared';
import '../../../styles/training-academy.css';

const responseData = (response) => response?.data || response || {};
const courseId = (course) => course?.course_id || course?.id;
const EMPTY_COURSES = [];

const certificateStatus = (certification) => {
  const days = certification.days_until_expiry;
  if (days == null) return { label: 'Valid', tone: 'valid' };
  if (days < 0) return { label: 'Expired', tone: 'expired' };
  if (days <= 30) return { label: 'Expiring soon', tone: 'expiring' };
  return { label: 'Valid', tone: 'valid' };
};

const statusLabel = (status) => {
  const labels = {
    pending: 'Not started',
    in_progress: 'In progress',
    completed: 'Completed',
    overdue: 'Overdue',
  };
  return labels[String(status || '').toLowerCase()] || 'Assigned';
};

function AcademyEmpty({ title, description }) {
  return (
    <div className="academy-empty-note">
      <strong>{title}</strong>
      <p>{description}</p>
    </div>
  );
}

export default function TrainingPage() {
  const workspace = useOutletContext() || {};
  const staff = workspace.me || {};
  const [dashboard, setDashboard] = useState(null);
  const [catalogue, setCatalogue] = useState([]);
  const [certifications, setCertifications] = useState([]);
  const [leaderboard, setLeaderboard] = useState([]);
  const [calendarSessions, setCalendarSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [actionError, setActionError] = useState('');
  const [view, setView] = useState('learning');
  const [selectedCourseId, setSelectedCourseId] = useState(null);
  const [savingKey, setSavingKey] = useState('');

  const loadAcademy = useCallback(async () => {
    setLoading(true);
    setError('');
    const results = await Promise.allSettled([
      staffApi.getMyTrainingDashboard(),
      staffApi.getMyTrainingCatalogue(),
      staffApi.getMyTrainingCertifications(),
      staffApi.getMyTrainingLeaderboard(),
      staffApi.getMyTrainingCalendar(),
    ]);

    const [
      dashboardResult,
      catalogueResult,
      certificationResult,
      leaderboardResult,
      calendarResult,
    ] = results;
    setDashboard(dashboardResult.status === 'fulfilled' ? responseData(dashboardResult.value) : null);
    setCatalogue(
      catalogueResult.status === 'fulfilled' && Array.isArray(responseData(catalogueResult.value).items)
        ? responseData(catalogueResult.value).items
        : [],
    );
    setCertifications(
      certificationResult.status === 'fulfilled' && Array.isArray(responseData(certificationResult.value).items)
        ? responseData(certificationResult.value).items
        : [],
    );
    setLeaderboard(
      leaderboardResult.status === 'fulfilled' && Array.isArray(responseData(leaderboardResult.value).items)
        ? responseData(leaderboardResult.value).items
        : [],
    );
    setCalendarSessions(
      calendarResult.status === 'fulfilled' && Array.isArray(responseData(calendarResult.value).items)
        ? responseData(calendarResult.value).items
        : [],
    );

    const failure = results.find((result) => result.status === 'rejected');
    if (failure) {
      setError(apiErrorMessage(failure.reason, 'Some Academy information could not be loaded.'));
    }
    setLoading(false);
  }, []);

  useEffect(() => { void loadAcademy(); }, [loadAcademy]);

  const assignedCourses = Array.isArray(dashboard?.assigned_courses) ? dashboard.assigned_courses : EMPTY_COURSES;
  const assignedById = useMemo(
    () => new Map(assignedCourses.map((course) => [courseId(course), course])),
    [assignedCourses],
  );
  const catalogueById = useMemo(
    () => new Map(catalogue.map((course) => [courseId(course), course])),
    [catalogue],
  );
  const visibleCourses = useMemo(() => {
    if (view === 'calendar') return [];
    if (view === 'learning') {
      return assignedCourses.map((assigned) => ({
        ...catalogueById.get(courseId(assigned)),
        ...assigned,
        id: courseId(assigned),
        assigned: true,
      }));
    }
    return catalogue.map((course) => ({
      ...course,
      ...(assignedById.get(courseId(course)) || {}),
      id: courseId(course),
      assigned: assignedById.has(courseId(course)),
    }));
  }, [assignedById, assignedCourses, catalogue, catalogueById, view]);

  const completion = dashboard?.completion || {};
  const completionPercent = Math.min(100, Math.max(0, Number(completion.percent) || 0));
  const staffName = staff.full_name
    || staff.display_name
    || [staff.first_name, staff.last_name].filter(Boolean).join(' ')
    || 'Team member';
  const roleName = staffRoleLabel(staff.staff_role || staff.designation || staff.role || 'staff');
  const completedCount = Number(completion.completed) || 0;
  const assignedCount = Number(completion.total) || assignedCourses.length;
  const expiringCount = certifications.filter((item) => certificateStatus(item).tone !== 'valid').length;
  const selectedCourse = assignedCourses.find((item) => courseId(item) === selectedCourseId);
  const skillMatrix = Array.isArray(dashboard?.competency_matrix)
    ? dashboard.competency_matrix
    : Array.isArray(dashboard?.skill_gaps) ? dashboard.skill_gaps : [];
  const gamification = dashboard?.gamification || {};
  const badges = Array.isArray(gamification.badges) ? gamification.badges : [];
  const careerPathway = dashboard?.career_pathway || {};
  const careerSkills = Array.isArray(careerPathway.skills) ? careerPathway.skills : [];
  const leaderboardTopThree = leaderboard.slice(0, 3);

  const openCourse = (id) => {
    setSelectedCourseId(id);
    setActionError('');
  };

  const completeProgress = async (id, moduleId) => {
    const key = `${id}:${moduleId || 'course'}`;
    setSavingKey(key);
    setActionError('');
    try {
      await staffApi.completeMyTrainingProgress(id, moduleId);
      await loadAcademy();
    } catch (requestError) {
      setActionError(apiErrorMessage(requestError, 'Course progress could not be saved.'));
    } finally {
      setSavingKey('');
    }
  };

  return (
    <main className="staff-page academy-page">
      <header className="academy-hero">
        <div className="academy-hero-copy">
          <p className="academy-eyebrow">STAFF · LEARNING & DEVELOPMENT</p>
          <h1>FoodSrijan Academy</h1>
          <p className="academy-intro">Build the skills, confidence, and certifications that make every shift stronger.</p>
          <div className="academy-identity">
            <span className="academy-avatar" aria-hidden="true">{staffName.split(/\s+/).map((part) => part[0]).join('').slice(0, 2).toUpperCase()}</span>
            <span>
              <strong>{staffName}</strong>
              <small>{roleName}</small>
            </span>
          </div>
        </div>
        <aside className="academy-progress-card" aria-label="Learning progress">
          <div className="academy-progress-heading">
            <span>Learning progress</span>
            <strong>{completionPercent}%</strong>
          </div>
          <div
            className="academy-progress-track"
            role="progressbar"
            aria-label="Learning progress"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={completionPercent}
          >
            <span style={{ width: `${completionPercent}%` }} />
          </div>
          <p>{completedCount} of {assignedCount} assigned courses completed</p>
        </aside>
        <aside className="academy-xp-card" aria-label="Academy achievements">
          <div className="academy-xp-heading">
            <span><FiAward aria-hidden="true" /> Academy achievements</span>
            <strong>{Number(gamification.xp_points) || 0} XP</strong>
          </div>
          <p>{gamification.level_name || 'Level 1 Academy Learner'}</p>
          <div className="academy-earned-badges">
            {badges.length ? badges.map((badge) => (
              <span className="academy-earned-badge" key={badge.id} title={badge.name}>
                {badge.icon_url
                  ? <img src={badge.icon_url} alt="" />
                  : <FiAward aria-hidden="true" />}
                <small>{badge.name}</small>
              </span>
            )) : <small className="academy-no-badges">Complete a training program to unlock your first badge.</small>}
          </div>
        </aside>
      </header>

      <section className="academy-summary-grid" aria-label="Learning summary">
        <article className="academy-summary-card">
          <span className="academy-summary-icon"><FiBookOpen aria-hidden="true" /></span>
          <span><small>Assigned courses</small><strong>{assignedCount}</strong></span>
        </article>
        <article className="academy-summary-card">
          <span className="academy-summary-icon is-teal"><FiCheck aria-hidden="true" /></span>
          <span><small>Courses completed</small><strong>{completedCount}</strong></span>
        </article>
        <article className="academy-summary-card">
          <span className="academy-summary-icon is-rose"><FiAward aria-hidden="true" /></span>
          <span><small>Certifications to review</small><strong>{expiringCount}</strong></span>
        </article>
      </section>

      <section className="academy-section">
        <div className="academy-section-heading">
          <div>
            <p className="academy-eyebrow">{view === 'calendar' ? 'LIVE LEARNING' : 'YOUR LEARNING PATH'}</p>
            <h2>{view === 'calendar' ? 'Training calendar' : 'Courses'}</h2>
            <p>{view === 'calendar'
              ? 'Upcoming sessions for your role and assigned training.'
              : 'Continue assigned learning or explore the role-specific catalogue.'}</p>
          </div>
          <div className="academy-actions">
            <div className="academy-segmented" role="group" aria-label="Training view">
              <button type="button" className={view === 'learning' ? 'is-selected' : ''} onClick={() => setView('learning')}>My Learning</button>
              <button type="button" className={view === 'catalogue' ? 'is-selected' : ''} onClick={() => setView('catalogue')}>Catalogue</button>
              <button
                type="button"
                className={view === 'calendar' ? 'is-selected' : ''}
                onClick={() => {
                  setView('calendar');
                  setSelectedCourseId(null);
                }}
              >
                Calendar
              </button>
            </div>
            <button type="button" className="academy-refresh" onClick={() => void loadAcademy()} disabled={loading} aria-label="Refresh Academy">
              <FiRefreshCw aria-hidden="true" />
              Refresh
            </button>
          </div>
        </div>

        {error ? <div className="academy-alert" role="alert">{error}</div> : null}
        {loading ? <LoadingBlock label="Loading your learning path" /> : null}
        {!loading && actionError ? <div className="academy-alert" role="alert">{actionError}</div> : null}
        {!loading && view === 'calendar' && !calendarSessions.length ? (
          <div className="academy-empty">
            <AcademyEmpty
              title="No upcoming sessions"
              description="Sessions for your role and assigned courses will appear here when scheduled."
            />
          </div>
        ) : null}
        {!loading && view === 'calendar' && calendarSessions.length ? (
          <div className="academy-calendar-list">
            {calendarSessions.map((session) => {
              const dateLabel = new Date(`${session.date}T00:00:00`).toLocaleDateString(undefined, {
                weekday: 'short',
                month: 'short',
                day: 'numeric',
              });
              const isLink = /^https?:\/\//i.test(session.location_or_link || '');
              return (
                <article className="academy-session-card" key={session.id}>
                  <div className="academy-session-date">
                    <FiCalendar aria-hidden="true" />
                    <strong>{dateLabel}</strong>
                  </div>
                  <div className="academy-session-copy">
                    <h3>{session.course_title}</h3>
                    <p>Trainer: {session.trainer_name}</p>
                  </div>
                  <div className="academy-session-meta">
                    <span><FiClock aria-hidden="true" /> {session.start_time}–{session.end_time}</span>
                    <span>
                      <FiMapPin aria-hidden="true" />
                      {isLink
                        ? <a href={session.location_or_link} target="_blank" rel="noreferrer">Join session</a>
                        : session.location_or_link}
                    </span>
                  </div>
                </article>
              );
            })}
          </div>
        ) : null}
        {!loading && view !== 'calendar' && !visibleCourses.length ? (
          <div className="academy-empty">
            <AcademyEmpty
              title={view === 'learning' ? 'No courses assigned yet' : 'No courses in your catalogue yet'}
              description={view === 'learning'
                ? 'Your manager will add learning assignments here when they are ready.'
                : 'Courses for your role will appear here when the catalogue is published.'}
            />
          </div>
        ) : null}

        {!loading && view !== 'calendar' && visibleCourses.length ? (
          <div className="academy-course-grid">
            {visibleCourses.map((course) => {
              const status = String(course.status || 'pending').toLowerCase();
              const mandatory = Boolean(course.is_mandatory);
              const selected = selectedCourseId === course.id;
              return (
                <article className={`academy-course-card${selected ? ' is-selected' : ''}`} key={`${course.id}-${course.assignment_id || 'catalogue'}`}>
                  <div className="academy-course-card-top">
                    <span className="academy-course-icon"><FiBookOpen aria-hidden="true" /></span>
                    <div className="academy-badges">
                      {mandatory ? <span className={`academy-badge is-mandatory${status === 'overdue' ? ' is-overdue' : ''}`}>Mandatory</span> : null}
                      {course.category?.name ? <span className="academy-badge">{course.category.name}</span> : null}
                    </div>
                  </div>
                  <h3>{course.title}</h3>
                  <p className="academy-course-description">{course.description || 'A focused learning module for your role and day-to-day work.'}</p>
                  <div className="academy-course-meta">
                    <span><FiClock aria-hidden="true" /> {Number(course.duration_minutes) || 0} min</span>
                    {course.due_date ? <span>Due {new Date(course.due_date).toLocaleDateString()}</span> : null}
                  </div>
                  {course.assigned ? (
                    <>
                      <div className="academy-course-progress-line">
                        <span>{statusLabel(status)}</span>
                        <strong>{Number(course.completion_percent) || 0}%</strong>
                      </div>
                      <div className="academy-course-track" aria-hidden="true">
                        <span style={{ width: `${Math.min(100, Number(course.completion_percent) || 0)}%` }} />
                      </div>
                    </>
                  ) : <p className="academy-unassigned-note">Available in your role catalogue</p>}
                  <button
                    type="button"
                    className="academy-course-button"
                    onClick={() => openCourse(course.id)}
                    disabled={!course.assigned || status === 'completed'}
                  >
                    {status === 'completed' ? 'Completed' : course.assigned ? (status === 'in_progress' ? 'Continue course' : 'Start course') : 'Not assigned'}
                  </button>
                </article>
              );
            })}
          </div>
        ) : null}

        {!loading && view !== 'calendar' && selectedCourse ? (
          <section className="academy-course-detail" aria-live="polite">
            <div className="academy-detail-heading">
              <div>
                <p className="academy-eyebrow">COURSE CONTENT</p>
                <h3>{selectedCourse.title}</h3>
                <p>{selectedCourse.description || 'Complete each module to finish this course.'}</p>
              </div>
              <button type="button" className="academy-text-button" onClick={() => setSelectedCourseId(null)}>Close</button>
            </div>
            {Array.isArray(selectedCourse.modules) && selectedCourse.modules.length ? (
              <ol className="academy-module-list">
                {selectedCourse.modules.map((module) => (
                  <li key={module.id}>
                    <div>
                      <span className={`academy-module-check${module.completed ? ' is-complete' : ''}`}>
                        {module.completed ? <FiCheck aria-hidden="true" /> : module.order + 1}
                      </span>
                      <span><strong>{module.title}</strong><small>{module.content_type.toUpperCase()} module</small></span>
                    </div>
                    {module.content_url ? <a href={module.content_url} target="_blank" rel="noreferrer">Open content</a> : null}
                    <button
                      type="button"
                      className="academy-module-button"
                      onClick={() => void completeProgress(courseId(selectedCourse), module.id)}
                      disabled={module.completed || savingKey === `${courseId(selectedCourse)}:${module.id}`}
                    >
                      {module.completed ? 'Complete' : savingKey === `${courseId(selectedCourse)}:${module.id}` ? 'Saving…' : 'Mark complete'}
                    </button>
                  </li>
                ))}
              </ol>
            ) : (
              <div className="academy-no-modules">
                <span>This course has no separate modules. Mark it complete when you have finished the material.</span>
                <button
                  type="button"
                  className="academy-course-button"
                  onClick={() => void completeProgress(courseId(selectedCourse))}
                  disabled={savingKey === `${courseId(selectedCourse)}:course`}
                >
                  {savingKey === `${courseId(selectedCourse)}:course` ? 'Saving…' : 'Mark course complete'}
                </button>
              </div>
            )}
          </section>
        ) : null}
      </section>

      <div className="academy-lower-grid">
        <section className="academy-section">
          <div className="academy-section-heading">
            <div>
              <p className="academy-eyebrow">CREDENTIALS</p>
              <h2>Certifications</h2>
              <p>Keep required certificates current and ready for review.</p>
            </div>
            <FiAward className="academy-heading-icon" aria-hidden="true" />
          </div>
          {!loading && !certifications.length ? (
            <div className="academy-empty"><AcademyEmpty title="No certifications recorded" description="Your certificates will appear here once they are added to your staff profile." /></div>
          ) : null}
          <div className="academy-cert-list">
            {certifications.map((certification) => {
              const status = certificateStatus(certification);
              return (
                <article className="academy-cert-card" key={certification.id}>
                  <span className={`academy-cert-status is-${status.tone}`}><FiAward aria-hidden="true" /></span>
                  <div className="academy-cert-copy">
                    <strong>{certification.name}</strong>
                    <small>
                      {certification.expiry_date
                        ? `${status.label} · Expires ${new Date(certification.expiry_date).toLocaleDateString()}`
                        : 'No expiry date recorded'}
                    </small>
                  </div>
                  <span className={`academy-badge is-${status.tone}`}>{status.label}</span>
                  {certification.certificate_url ? (
                    <a className="academy-cert-link" href={certification.certificate_url} target="_blank" rel="noreferrer" aria-label={`View ${certification.name} certificate`}>View</a>
                  ) : null}
                </article>
              );
            })}
          </div>
        </section>

        <section className="academy-section">
          <div className="academy-section-heading">
            <div>
              <p className="academy-eyebrow">ROLE READINESS</p>
              <h2>Skill matrix</h2>
              <p>Current capability compared with the level expected for {roleName}.</p>
            </div>
            <FiTarget className="academy-heading-icon" aria-hidden="true" />
          </div>
          {!loading && !skillMatrix.length ? (
            <div className="academy-empty"><AcademyEmpty title="No skill framework assigned" description="Your role skill expectations will appear here when the framework is configured." /></div>
          ) : null}
          <div className="academy-skill-list">
            {skillMatrix.map((skill) => (
              <article className="academy-skill-card" key={skill.skill_name}>
                <div className="academy-skill-heading">
                  <strong>{skill.skill_name}</strong>
                  <span>{skill.current_level}/{skill.required_level} <small>current / required</small></span>
                </div>
                <div className="academy-skill-meter" role="meter" aria-label={`${skill.skill_name} skill level`} aria-valuemin={0} aria-valuemax={5} aria-valuenow={skill.current_level}>
                  {Array.from({ length: 5 }, (_, index) => {
                    const level = index + 1;
                    const current = level <= skill.current_level;
                    const required = level <= skill.required_level;
                    return <i key={level} className={`${current ? 'is-current' : ''}${required && !current ? ' is-required' : ''}`} />;
                  })}
                </div>
                <div className="academy-skill-foot">
                  <span>{skill.gap > 0 ? `${skill.gap} level${skill.gap === 1 ? '' : 's'} to target` : 'Target achieved'}</span>
                  {skill.recommended_courses?.length ? <small>Recommended: {skill.recommended_courses.map((item) => item.title).join(', ')}</small> : null}
                </div>
              </article>
            ))}
          </div>
          <div className="academy-skill-legend"><span><i className="is-current" /> Current</span><span><i className="is-required" /> Required</span></div>
        </section>

        <section className="academy-section">
          <div className="academy-section-heading">
            <div>
              <p className="academy-eyebrow">NEXT STEP</p>
              <h2>Career pathway</h2>
              <p>Build the competencies for your next role.</p>
            </div>
            <FiArrowRight className="academy-heading-icon" aria-hidden="true" />
          </div>
          <div className="academy-career-roadmap">
            <div>
              <small>Current role</small>
              <strong>{careerPathway.current_role || roleName}</strong>
            </div>
            <FiArrowRight aria-hidden="true" />
            <div>
              <small>Next role</small>
              <strong>{careerPathway.next_role_name || 'Not configured'}</strong>
            </div>
          </div>
          {careerPathway.is_configured ? (
            <>
              <div className="academy-career-progress-label">
                <span>{careerPathway.completed_skills} of {careerPathway.required_skills} skills ready</span>
                <strong>{Number(careerPathway.progress_percent) || 0}%</strong>
              </div>
              <div
                className="academy-progress-track"
                role="progressbar"
                aria-label="Career pathway progress"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={Number(careerPathway.progress_percent) || 0}
              >
                <span style={{ width: `${Math.min(100, Number(careerPathway.progress_percent) || 0)}%` }} />
              </div>
              <ul className="academy-career-skills">
                {careerSkills.map((skill) => (
                  <li key={skill.skill_name} className={skill.complete ? 'is-complete' : ''}>
                    <FiCheck aria-hidden="true" />
                    <span>{skill.skill_name}</span>
                    <small>{skill.current_level}/{skill.required_level}</small>
                  </li>
                ))}
              </ul>
            </>
          ) : (
            <div className="academy-empty-note">
              <strong>Pathway competencies are not configured yet</strong>
              <p>Your Academy administrator can add the skills required for progression.</p>
            </div>
          )}
        </section>
      </div>

      <section className="academy-section academy-leaderboard">
        <div className="academy-section-heading">
          <div>
            <p className="academy-eyebrow">OUTLET LEARNING MOMENTUM</p>
            <h2>Academy leaderboard</h2>
            <p>Top learners in your outlet, ranked by earned XP.</p>
          </div>
          <FiAward className="academy-heading-icon" aria-hidden="true" />
        </div>
        {!loading && !leaderboardTopThree.length ? (
          <AcademyEmpty title="Leaderboard is ready" description="Earn XP by completing assigned courses to appear here." />
        ) : null}
        <ol className="academy-leaderboard-list">
          {leaderboardTopThree.map((learner) => (
            <li className={learner.is_current_user ? 'is-current-user' : ''} key={learner.user_id}>
              <span className="academy-leaderboard-rank">{learner.rank}</span>
              <span className="academy-leaderboard-copy">
                <strong>{learner.name}{learner.is_current_user ? ' · You' : ''}</strong>
                <small>{learner.role || 'Staff member'}</small>
              </span>
              <strong className="academy-leaderboard-xp">{learner.xp_points} XP</strong>
            </li>
          ))}
        </ol>
      </section>
    </main>
  );
}
