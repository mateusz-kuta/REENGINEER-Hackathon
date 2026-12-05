export type DependencyType = 'FS' | 'SS' | 'FF' | 'SF';

export type ConstraintType =
  | 'ASAP'
  | 'ALAP'
  | 'SNET'
  | 'SNLT'
  | 'FNET'
  | 'FNLT'
  | 'MSO'
  | 'MFO';

export interface DependencyRef {
  predecessorUid: string;
  type: DependencyType;
  lagMinutes: number;
}

export interface WorkingWindow {
  startMinuteOfDay: number;
  endMinuteOfDay: number;
}

export interface CalendarDef {
  id: string;
  name: string;
  weeklyWorkingWindows: Record<number, WorkingWindow[]>;
  exceptions: Record<string, WorkingWindow[] | 'NON_WORKING'>;
}

export interface TaskInput {
  uid: string;
  id: number;
  name: string;
  outlineLevel: number;
  isSummary: boolean;
  isMilestone: boolean;
  durationMinutes: number;
  calendarId?: string;
  constraintType: ConstraintType;
  constraintDate?: string;
  predecessors: DependencyRef[];
  cost?: number;
}

export interface TaskScheduled extends TaskInput {
  start: string;
  finish: string;
  earlyStart?: string;
  earlyFinish?: string;
  lateStart?: string;
  lateFinish?: string;
  totalSlackMinutes: number;
  freeSlackMinutes: number;
  isCritical: boolean;
}

export interface ProjectSchedule {
  projectId: string;
  projectStart: string;
  defaultCalendarId: string;
  calendars: CalendarDef[];
  tasks: TaskScheduled[];
  totalCost: number;
}
