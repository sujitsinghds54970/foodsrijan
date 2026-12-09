import React, { useCallback, useEffect, useState } from 'react';
import { trainingAdminApi } from '../../../services/trainingAdminApi';
import '../../../styles/academy-admin.css';

const emptyCourse = {
  title: '',
  description: '',
  category_name: '',
  is_mandatory: true,
  target_role: 'All',
  duration_minutes: '0',
};

const emptyModule = {
  title: '',
  content_type: 'video',
  content_url: '',
};

function getErrorMessage(error) {
  const detail = error?.response?.data?.detail;
  return typeof detail === 'string'
    ? detail
    : 'The Academy request could not be completed. Please review the form and try again.';
}

function AcademyAdminPage({ scope = 'company' }) {
  const [companyId, setCompanyId] = useState('');
  const [catalogue, setCatalogue] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [courseForm, setCourseForm] = useState(emptyCourse);
  const [moduleCourseId, setModuleCourseId] = useState('');
  const [moduleForm, setModuleForm] = useState(emptyModule);
  const [programTitle, setProgramTitle] = useState('');
  const [programDescription, setProgramDescription] = useState('');
  const [programCourseId, setProgramCourseId] = useState('');
  const [orderedCourseIds, setOrderedCourseIds] = useState([]);
  const [ruleRole, setRuleRole] = useState('');
  const [ruleProgramId, setRuleProgramId] = useState('');
  const [ruleDueDays, setRuleDueDays] = useState('30');
  const [simulationStaffId, setSimulationStaffId] = useState('');
  const [simulationResult, setSimulationResult] = useState(null);

  const refreshCatalogue = useCallback(async () => {
    const result = await trainingAdminApi.catalogue(
      scope,
      companyId || undefined,
    );
    setCatalogue(result);
    return result;
  }, [scope, companyId]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');
    trainingAdminApi.catalogue(scope, companyId || undefined)
      .then((result) => {
        if (active) setCatalogue(result);
      })
      .catch((requestError) => {
        if (active) setError(getErrorMessage(requestError));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [scope, companyId]);

  useEffect(() => {
    if (!catalogue?.courses?.length) {
      setModuleCourseId('');
      return;
    }
    if (!catalogue.courses.some((course) => String(course.id) === moduleCourseId)) {
      setModuleCourseId(String(catalogue.courses[0].id));
    }
  }, [catalogue, moduleCourseId]);

  useEffect(() => {
    if (!catalogue?.programs?.length) {
      setRuleProgramId('');
      return;
    }
    if (!catalogue.programs.some((program) => String(program.id) === ruleProgramId)) {
      setRuleProgramId(String(catalogue.programs[0].id));
    }
  }, [catalogue, ruleProgramId]);

  useEffect(() => {
    if (!catalogue?.staff?.length) {
      setSimulationStaffId('');
      return;
    }
    if (!catalogue.staff.some((staff) => String(staff.id) === simulationStaffId)) {
      setSimulationStaffId(String(catalogue.staff[0].id));
    }
  }, [catalogue, simulationStaffId]);

  const runAction = async (label, action) => {
    setBusy(label);
    setError('');
    setNotice('');
    setSimulationResult(null);
    try {
      await action();
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setBusy('');
    }
  };

  const selectedModuleCourse = catalogue?.courses.find(
    (course) => String(course.id) === moduleCourseId,
  );
  const availableProgramCourses = catalogue?.courses.filter(
    (course) => !orderedCourseIds.includes(course.id),
  ) || [];

  const submitCourse = (event) => {
    event.preventDefault();
    runAction('course', async () => {
      await trainingAdminApi.createCourse(scope, companyId || undefined, {
        ...courseForm,
        duration_minutes: Number(courseForm.duration_minutes),
      });
      setCourseForm(emptyCourse);
      setNotice('Course created and added to the curriculum.');
      await refreshCatalogue();
    });
  };

  const submitModule = (event) => {
    event.preventDefault();
    if (!moduleCourseId) return;
    runAction('module', async () => {
      await trainingAdminApi.addModule(
        scope,
        companyId || undefined,
        Number(moduleCourseId),
        moduleForm,
      );
      setModuleForm(emptyModule);
      setNotice('Module added to the end of the course sequence.');
      await refreshCatalogue();
    });
  };

  const submitProgram = (event) => {
    event.preventDefault();
    if (!orderedCourseIds.length) return;
    runAction('program', async () => {
      await trainingAdminApi.createProgram(scope, companyId || undefined, {
        title: programTitle,
        description: programDescription,
        course_ids: orderedCourseIds,
      });
      setProgramTitle('');
      setProgramDescription('');
      setOrderedCourseIds([]);
      setNotice('Training program created with the displayed course sequence.');
      await refreshCatalogue();
    });
  };

  const submitRule = (event) => {
    event.preventDefault();
    runAction('rule', async () => {
      await trainingAdminApi.saveRule(scope, companyId || undefined, {
        role_name: ruleRole,
        program_id: Number(ruleProgramId),
        due_days: Number(ruleDueDays),
      });
      setRuleRole('');
      setNotice('Automation rule saved for this company.');
      await refreshCatalogue();
    });
  };

  const deleteRule = (ruleId) => {
    runAction('delete-rule', async () => {
      await trainingAdminApi.deleteRule(scope, companyId || undefined, ruleId);
      setNotice('Automation rule removed.');
      await refreshCatalogue();
    });
  };

  const simulateNewHire = () => {
    const staff = catalogue?.staff.find(
      (item) => String(item.id) === simulationStaffId,
    );
    if (!staff) return;
    runAction('simulate', async () => {
      const result = await trainingAdminApi.simulateJoin(
        scope,
        companyId || undefined,
        {
          event: 'employee_joined',
          user_id: staff.id,
          role: staff.role,
        },
      );
      setSimulationResult(result);
      setNotice('');
      if (result.assigned) await refreshCatalogue();
    });
  };

  if (loading) {
    return (
      <main className="academy-admin-page" aria-live="polite">
        <div className="academy-admin-state">Loading Academy administration…</div>
      </main>
    );
  }

  if (!catalogue) {
    return (
      <main className="academy-admin-page">
        <div className="academy-admin-state is-error" role="alert">{error}</div>
      </main>
    );
  }

  const companySelected = Boolean(catalogue.company);

  return (
    <main className="academy-admin-page">
      <header className="academy-admin-header">
        <div>
          <span className="academy-admin-eyebrow">FoodSrijan Academy · Administration</span>
          <h1>Curriculum &amp; Automation</h1>
          <p>Build role-ready learning paths and test onboarding assignments from one control surface.</p>
        </div>
        {companySelected && (
          <span className="academy-admin-company">{catalogue.company.name}</span>
        )}
      </header>

      {scope === 'super' && (
        <section className="academy-admin-company-picker">
          <label htmlFor="academy-admin-company">Manage company curriculum</label>
          <select
            id="academy-admin-company"
            value={companyId}
            onChange={(event) => setCompanyId(event.target.value)}
          >
            <option value="">Select a company</option>
            {catalogue.companies.map((company) => (
              <option value={company.id} key={company.id}>{company.name}</option>
            ))}
          </select>
        </section>
      )}

      {error && <div className="academy-admin-alert is-error" role="alert">{error}</div>}
      {notice && <div className="academy-admin-alert is-success" role="status">{notice}</div>}

      {!companySelected ? (
        <div className="academy-admin-state">
          Select a company to manage its courses, programs, and automation rules.
        </div>
      ) : (
        <>
          <section className="academy-admin-section" aria-labelledby="academy-course-builder">
            <div className="academy-admin-section-title">
              <span className="academy-admin-step">01</span>
              <div>
                <span className="academy-admin-eyebrow">Curriculum foundation</span>
                <h2 id="academy-course-builder">Course builder</h2>
              </div>
            </div>
            <div className="academy-admin-builder-grid">
              <form className="academy-admin-form" onSubmit={submitCourse}>
                <h3>Create a course</h3>
                <label className="academy-admin-field">
                  Course title
                  <input
                    required
                    minLength="2"
                    maxLength="200"
                    value={courseForm.title}
                    onChange={(event) => setCourseForm({ ...courseForm, title: event.target.value })}
                    placeholder="Kitchen Orientation"
                  />
                </label>
                <label className="academy-admin-field">
                  Category
                  <input
                    required
                    minLength="2"
                    maxLength="120"
                    list="academy-category-options"
                    value={courseForm.category_name}
                    onChange={(event) => setCourseForm({ ...courseForm, category_name: event.target.value })}
                    placeholder="Kitchen, Service, Food Safety…"
                  />
                  <datalist id="academy-category-options">
                    {catalogue.categories.map((category) => (
                      <option key={category.id} value={category.name} />
                    ))}
                  </datalist>
                </label>
                <label className="academy-admin-field">
                  Description
                  <textarea
                    rows="3"
                    value={courseForm.description}
                    onChange={(event) => setCourseForm({ ...courseForm, description: event.target.value })}
                    placeholder="What learners will be able to do after this course"
                  />
                </label>
                <div className="academy-admin-form-row">
                  <label className="academy-admin-field">
                    Target role
                    <input
                      value={courseForm.target_role}
                      onChange={(event) => setCourseForm({ ...courseForm, target_role: event.target.value })}
                      placeholder="All"
                    />
                  </label>
                  <label className="academy-admin-field">
                    Duration (minutes)
                    <input
                      type="number"
                      min="0"
                      max="100000"
                      value={courseForm.duration_minutes}
                      onChange={(event) => setCourseForm({ ...courseForm, duration_minutes: event.target.value })}
                    />
                  </label>
                </div>
                <label className="academy-admin-check">
                  <input
                    type="checkbox"
                    checked={courseForm.is_mandatory}
                    onChange={(event) => setCourseForm({ ...courseForm, is_mandatory: event.target.checked })}
                  />
                  Mandatory training
                </label>
                <button className="academy-admin-primary" type="submit" disabled={Boolean(busy)}>
                  {busy === 'course' ? 'Creating…' : 'Create course'}
                </button>
              </form>

              <div className="academy-admin-form">
                <h3>Course modules</h3>
                {catalogue.courses.length > 0 ? (
                  <>
                    <label className="academy-admin-field">
                      Course
                      <select
                        value={moduleCourseId}
                        onChange={(event) => setModuleCourseId(event.target.value)}
                      >
                        {catalogue.courses.map((course) => (
                          <option value={course.id} key={course.id}>{course.title}</option>
                        ))}
                      </select>
                    </label>
                    <form onSubmit={submitModule}>
                      <label className="academy-admin-field">
                        Module title
                        <input
                          required
                          minLength="2"
                          maxLength="200"
                          value={moduleForm.title}
                          onChange={(event) => setModuleForm({ ...moduleForm, title: event.target.value })}
                          placeholder="Food storage basics"
                        />
                      </label>
                      <div className="academy-admin-form-row">
                        <label className="academy-admin-field">
                          Content type
                          <select
                            value={moduleForm.content_type}
                            onChange={(event) => setModuleForm({ ...moduleForm, content_type: event.target.value })}
                          >
                            <option value="video">Video</option>
                            <option value="pdf">PDF</option>
                            <option value="text">Text</option>
                          </select>
                        </label>
                        <label className="academy-admin-field">
                          Content URL
                          <input
                            type="url"
                            value={moduleForm.content_url}
                            onChange={(event) => setModuleForm({ ...moduleForm, content_url: event.target.value })}
                            placeholder="https://…"
                          />
                        </label>
                      </div>
                      <button className="academy-admin-secondary" type="submit" disabled={Boolean(busy)}>
                        {busy === 'module' ? 'Adding…' : 'Add module'}
                      </button>
                    </form>
                    <ol className="academy-admin-module-list">
                      {(selectedModuleCourse?.modules || []).map((module) => (
                        <li key={module.id}>
                          <span>{module.module_order + 1}</span>
                          <div>
                            <strong>{module.title}</strong>
                            <small>{module.content_type.toUpperCase()}</small>
                          </div>
                        </li>
                      ))}
                      {!selectedModuleCourse?.modules.length && (
                        <li className="academy-admin-empty-row">No modules added yet.</li>
                      )}
                    </ol>
                  </>
                ) : (
                  <p className="academy-admin-empty-row">Create a course before adding modules.</p>
                )}
              </div>
            </div>
          </section>

          <section className="academy-admin-section" aria-labelledby="academy-program-builder">
            <div className="academy-admin-section-title">
              <span className="academy-admin-step">02</span>
              <div>
                <span className="academy-admin-eyebrow">Sequenced learning paths</span>
                <h2 id="academy-program-builder">Program builder</h2>
              </div>
            </div>
            <div className="academy-admin-builder-grid">
              <form className="academy-admin-form" onSubmit={submitProgram}>
                <h3>Build a program</h3>
                <label className="academy-admin-field">
                  Program title
                  <input
                    required
                    minLength="2"
                    maxLength="200"
                    value={programTitle}
                    onChange={(event) => setProgramTitle(event.target.value)}
                    placeholder="Kitchen Professional Level 1"
                  />
                </label>
                <label className="academy-admin-field">
                  Description
                  <textarea
                    rows="3"
                    value={programDescription}
                    onChange={(event) => setProgramDescription(event.target.value)}
                    placeholder="Describe the intended role or milestone"
                  />
                </label>
                <div className="academy-admin-field">
                  <label htmlFor="academy-program-course">Add a course to the sequence</label>
                  <div className="academy-admin-add-course">
                    <select
                      id="academy-program-course"
                      value={programCourseId}
                      onChange={(event) => setProgramCourseId(event.target.value)}
                      disabled={!availableProgramCourses.length}
                    >
                      {availableProgramCourses.map((course) => (
                        <option value={course.id} key={course.id}>{course.title}</option>
                      ))}
                    </select>
                    <button
                      className="academy-admin-secondary"
                      type="button"
                      disabled={!programCourseId || !availableProgramCourses.length}
                      onClick={() => {
                        setOrderedCourseIds([...orderedCourseIds, Number(programCourseId)]);
                        setProgramCourseId('');
                      }}
                    >
                      Add
                    </button>
                  </div>
                </div>
                <ol className="academy-admin-sequence">
                  {orderedCourseIds.map((id, index) => {
                    const course = catalogue.courses.find((item) => item.id === id);
                    return (
                      <li key={id}>
                        <span className="academy-admin-sequence-number">{index + 1}</span>
                        <strong>{course?.title || 'Course unavailable'}</strong>
                        <div>
                          <button
                            type="button"
                            aria-label={`Move ${course?.title || 'course'} up`}
                            disabled={index === 0}
                            onClick={() => {
                              const next = [...orderedCourseIds];
                              [next[index - 1], next[index]] = [next[index], next[index - 1]];
                              setOrderedCourseIds(next);
                            }}
                          >
                            Up
                          </button>
                          <button
                            type="button"
                            aria-label={`Move ${course?.title || 'course'} down`}
                            disabled={index === orderedCourseIds.length - 1}
                            onClick={() => {
                              const next = [...orderedCourseIds];
                              [next[index + 1], next[index]] = [next[index], next[index + 1]];
                              setOrderedCourseIds(next);
                            }}
                          >
                            Down
                          </button>
                          <button
                            type="button"
                            aria-label={`Remove ${course?.title || 'course'}`}
                            onClick={() => setOrderedCourseIds(orderedCourseIds.filter((item) => item !== id))}
                          >
                            Remove
                          </button>
                        </div>
                      </li>
                    );
                  })}
                  {!orderedCourseIds.length && (
                    <li className="academy-admin-empty-row">Add courses to set their learning order.</li>
                  )}
                </ol>
                <button
                  className="academy-admin-primary"
                  type="submit"
                  disabled={!orderedCourseIds.length || Boolean(busy)}
                >
                  {busy === 'program' ? 'Creating…' : 'Create program'}
                </button>
              </form>

              <div className="academy-admin-form">
                <h3>Existing programs</h3>
                <div className="academy-admin-program-list">
                  {catalogue.programs.map((program) => (
                    <article key={program.id}>
                      <div>
                        <strong>{program.title}</strong>
                        <small>{program.courses.length} courses</small>
                      </div>
                      <ol>
                        {program.courses.map((course) => (
                          <li key={course.id}>
                            <span>{course.sequence}.</span> {course.title}
                          </li>
                        ))}
                      </ol>
                    </article>
                  ))}
                  {!catalogue.programs.length && (
                    <p className="academy-admin-empty-row">No programs have been created yet.</p>
                  )}
                </div>
              </div>
            </div>
          </section>

          <section className="academy-admin-section" aria-labelledby="academy-automation">
            <div className="academy-admin-section-title">
              <span className="academy-admin-step">03</span>
              <div>
                <span className="academy-admin-eyebrow">People operations</span>
                <h2 id="academy-automation">Automation rules engine</h2>
              </div>
            </div>
            <div className="academy-admin-builder-grid">
              <form className="academy-admin-form" onSubmit={submitRule}>
                <h3>Map a role to an onboarding program</h3>
                <label className="academy-admin-field">
                  Role name
                  <input
                    required
                    minLength="2"
                    maxLength="80"
                    list="academy-role-options"
                    value={ruleRole}
                    onChange={(event) => setRuleRole(event.target.value)}
                    placeholder="Chef"
                  />
                  <datalist id="academy-role-options">
                    {[...new Set(catalogue.staff.map((staff) => staff.role).filter(Boolean))]
                      .map((role) => <option value={role} key={role} />)}
                  </datalist>
                </label>
                <label className="academy-admin-field">
                  Onboarding program
                  <select
                    required
                    value={ruleProgramId}
                    onChange={(event) => setRuleProgramId(event.target.value)}
                    disabled={!catalogue.programs.length}
                  >
                    {catalogue.programs.map((program) => (
                      <option value={program.id} key={program.id}>{program.title}</option>
                    ))}
                  </select>
                </label>
                <label className="academy-admin-field academy-admin-days">
                  Due in (days)
                  <input
                    type="number"
                    min="0"
                    max="365"
                    value={ruleDueDays}
                    onChange={(event) => setRuleDueDays(event.target.value)}
                  />
                </label>
                <button
                  className="academy-admin-primary"
                  type="submit"
                  disabled={!ruleProgramId || Boolean(busy)}
                >
                  {busy === 'rule' ? 'Saving…' : 'Save role rule'}
                </button>
                <div className="academy-admin-rules">
                  {catalogue.automation_rules.map((rule) => (
                    <div className="academy-admin-rule" key={rule.id}>
                      <span>
                        <strong>{rule.role_name}</strong>
                        <small>{rule.program_title} · Due in {rule.due_days} days</small>
                      </span>
                      <button
                        type="button"
                        disabled={Boolean(busy)}
                        onClick={() => deleteRule(rule.id)}
                      >
                        Remove
                      </button>
                    </div>
                  ))}
                  {!catalogue.automation_rules.length && (
                    <p className="academy-admin-empty-row">No onboarding rules configured.</p>
                  )}
                </div>
              </form>

              <div className="academy-admin-form academy-admin-simulation">
                <span className="academy-admin-eyebrow">Test-only action</span>
                <h3>Simulate new hire</h3>
                <p>
                  Simulate an <code>employee_joined</code> event for an active employee in this company.
                  The event uses their current role and applies its saved onboarding rule.
                </p>
                <label className="academy-admin-field">
                  Employee
                  <select
                    value={simulationStaffId}
                    onChange={(event) => setSimulationStaffId(event.target.value)}
                    disabled={!catalogue.staff.length}
                  >
                    {catalogue.staff.map((staff) => (
                      <option value={staff.id} key={staff.id}>
                        {staff.name} · {staff.role || 'Role not set'}
                      </option>
                    ))}
                  </select>
                </label>
                <button
                  className="academy-admin-secondary"
                  type="button"
                  disabled={!simulationStaffId || Boolean(busy)}
                  onClick={simulateNewHire}
                >
                  {busy === 'simulate' ? 'Simulating…' : 'Simulate employee joined'}
                </button>
                {!catalogue.staff.length && (
                  <p className="academy-admin-empty-row">No active staff with an assigned outlet.</p>
                )}
                {simulationResult && (
                  <div
                    className={`academy-admin-simulation-result ${simulationResult.assigned ? 'is-success' : 'is-neutral'}`}
                    role="status"
                  >
                    <strong>
                      {simulationResult.assigned
                        ? (simulationResult.already_assigned ? 'Already assigned' : 'Assignment created')
                        : 'No assignment created'}
                    </strong>
                    <span>{simulationResult.message}</span>
                    {simulationResult.due_date && <small>Due {simulationResult.due_date}</small>}
                  </div>
                )}
              </div>
            </div>
          </section>
        </>
      )}
    </main>
  );
}

export default AcademyAdminPage;
