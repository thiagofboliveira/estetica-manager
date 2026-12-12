import { api } from "@/lib/http/client";
import type { Money } from "@/lib/money/money";

export type TimelineEventType =
  | "SESSION"
  | "SALE"
  | "BOOKING"
  | "ANAMNESIS"
  | "PHOTO"
  | "LOYALTY";

export type TimelineEvent = {
  type: TimelineEventType;
  /** Instante UTC (ISO 8601). */
  occurred_at: string;
  title: string;
  detail: string | null;
  /** Só em SALE; string decimal vinda do backend (I1). */
  amount: Money | null;
  status: string | null;
  ref_id: string;
};

export type PatientTimeline = {
  items: TimelineEvent[];
  limit: number;
  offset: number;
  has_more: boolean;
};

export const timelineApi = {
  get(patientId: string, offset: number, limit = 50): Promise<PatientTimeline> {
    return api.get<PatientTimeline>(
      `/patients/${patientId}/timeline?limit=${limit}&offset=${offset}`
    );
  },
};
