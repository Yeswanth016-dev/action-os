export const dashboardZone = 'Asia/Kolkata';

export function dashboardDateKey(value) {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone:dashboardZone, year:'numeric', month:'2-digit', day:'2-digit',
  }).formatToParts(new Date(value));
  const p = Object.fromEntries(parts.map(v => [v.type, v.value]));
  return p.year + '-' + p.month + '-' + p.day;
}

export function taskProgress(progress) {
  const total = progress ? progress.completed_tasks + progress.open_tasks + progress.awaiting_confirmation_tasks : 0;
  return {total, percent:total ? Math.round(progress.completed_tasks / total * 100) : 0};
}

export function nextScheduled(schedule, now) {
  return [...schedule].sort((a, b) => a.at.localeCompare(b.at))
    .find(item => item.status !== 'completed' && new Date(item.at).getTime() + item.minutes * 60000 > new Date(now).getTime());
}

export function completedDays(week, tasks) {
  const counts = new Map();
  for (const task of tasks) {
    if (!task.completed_at) continue;
    const day = dashboardDateKey(task.completed_at);
    counts.set(day, (counts.get(day) || 0) + 1);
  }
  return week.map(day => ({...day, completed:counts.get(day.date) || 0}));
}
