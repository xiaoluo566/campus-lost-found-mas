// JSON contracts for /api/v1. Dates and times remain serialized strings.
export interface ApiResponse<T> {
  code: number
  message: string
  data: T
}

export type LlmMode = 'offline_heuristic' | 'openai_compatible'

export interface HealthDTO {
  status: 'healthy'
  database: 'ok'
  llm_mode: LlmMode
  version: string
}

export type UserRole = 'student' | 'admin'

export interface RegisterRequest {
  student_no: string
  email: string
  username: string
  password: string
}

export interface LoginRequest {
  account: string
  password: string
}

export interface UserDTO {
  id: number
  student_no: string
  email: string
  username: string
  role: UserRole
  reputation_score: number
  created_at: string
}

export interface LoginResponse {
  access_token: string
  token_type: 'bearer'
  user: UserDTO
}

export type ItemType = 'lost' | 'found'
export type ItemCategory = 'electronics' | 'card' | 'keys' | 'book' | 'bag' | 'accessory' | 'other'
export type ItemStatus = 'open' | 'negotiating' | 'matched' | 'closed'

export interface HandoverPreferenceDTO {
  preferred_zones: string[]
  preferred_slots: string[]
}

export interface PrivateFeatureInput {
  feature_key: string
  prompt_hint: string
  expected_answer: string
}

interface ItemFields {
  item_type: ItemType
  title: string
  category: ItemCategory
  campus_zone: string
  event_time: string
  public_summary: string
}

// Server defaults apply to omitted fields, including both preference lists.
export interface ItemCreateRequest extends ItemFields {
  color?: string
  brand?: string
  estimated_value?: number
  tags?: string[]
  finder_preferences?: Partial<HandoverPreferenceDTO> | null
  private_features?: PrivateFeatureInput[]
}

// PATCH rejects explicit null and never allows changes to item_type.
export interface ItemUpdateRequest extends Partial<Omit<ItemCreateRequest, 'item_type' | 'finder_preferences'>> {
  finder_preferences?: Partial<HandoverPreferenceDTO>
  status?: 'open' | 'closed'
}

export interface ItemPublicDTO extends ItemFields {
  id: number
  owner_id: number
  color: string
  brand: string
  estimated_value: number
  tags: string[]
  finder_preferences: HandoverPreferenceDTO | null
  image_url: string | null
  status: ItemStatus
  private_feature_count: number
  created_at: string
  updated_at: string
}

export interface ItemPageDTO {
  items: ItemPublicDTO[]
  total: number
  page: number
  page_size: number
}

export interface ItemDeletedDTO {
  deleted_item_id: number
  status: 'closed'
}

export interface ImageUploadDTO {
  item_id: number
  image_url: string
}

export type AgentRole = 'MatcherAgent' | 'FinderAgent' | 'SeekerAgent' | 'ArbiterAgent'

export interface AgentRegistryEntry {
  agent_id: AgentRole
  role: 'MATCHER' | 'FINDER' | 'SEEKER' | 'ARBITER'
  capability: string
}

export interface CampusZoneDTO {
  code: string
  name: string
  x: number
  y: number
  safe_handover_weight: number
}

export interface AgentRegistryDTO {
  agents: AgentRegistryEntry[]
  campus_zones: CampusZoneDTO[]
  llm_mode: LlmMode
}

export interface AgentMetricsDTO {
  total_negotiations: number
  decision_counts: Partial<Record<ArbiterDecision, number>>
  llm_cache_entries: number
  llm_cache_total_hits: number
}

export interface ExtractRequest {
  text: string
}

export interface FeaturesDTO {
  category: ItemCategory
  color: string
  brand: string
  campus_zone: string
  tags: string[]
  source: 'offline_heuristic' | 'llm_live' | 'llm_cache'
}

export interface DemoItemsDTO {
  lost_items: ItemPublicDTO[]
  found_items: ItemPublicDTO[]
}

export interface MatchBreakdownDTO {
  category_score: number
  text_score: number
  spatial_score: number
  temporal_score: number
  attribute_score: number
}

export interface MatchCandidateDTO {
  found_item: ItemPublicDTO
  total_score: number
  breakdown: MatchBreakdownDTO
  explanation: string
}

export interface MatchResultDTO {
  lost_item: ItemPublicDTO
  candidates: MatchCandidateDTO[]
}

export type NegotiationState =
  | 'INIT'
  | 'CHALLENGING'
  | 'BARGAINING'
  | 'ARBITRATING'
  | 'APPROVED'
  | 'NEED_EVIDENCE'
  | 'REJECTED'
  | 'ESCALATED'
  | 'COMPLETED'

export type ArbiterDecision =
  | 'AUTO_APPROVE'
  | 'REQUIRE_MORE_EVIDENCE'
  | 'REJECT_SUSPICIOUS'
  | 'ESCALATE_ADMIN'

export type AdminDecision = 'approve' | 'reject'

export type AgentPerformative =
  | 'PROPOSE'
  | 'CHALLENGE'
  | 'RESPOND'
  | 'COUNTER_PROPOSE'
  | 'VERIFY'
  | 'ACCEPT'
  | 'REJECT'
  | 'ESCALATE'

export type EventType =
  | 'MATCH_COMPLETED'
  | 'EVIDENCE_REQUIRED'
  | 'ARBITER_APPROVED'
  | 'ARBITER_ESCALATED'
  | 'ARBITER_REJECTED'
  | 'ADMIN_RESOLVED'
  | 'HANDOVER_COMPLETED'

export interface StartRequest {
  lost_item_id: number
  found_item_id: number
}

export interface Answer {
  challenge_id: number
  answer: string
}

export interface SeekerPreferences extends Partial<HandoverPreferenceDTO> {
  urgency?: number
}

export interface RespondRequest {
  answers: Answer[]
  seeker_preferences?: SeekerPreferences
}

export interface ChallengePublicDTO {
  id: number
  question: string
  answer_score: number | null
  is_passed: boolean
}

export interface AgentMessageDTO {
  id: number
  round_no: number
  sender_agent: string
  receiver_agent: string
  performative: AgentPerformative
  summary: string
  content: Record<string, unknown>
  created_at: string
}

export interface AdminHandoverPlanInput {
  meeting_point: string
  time_slot: string
}

export interface HandoverPlanDTO extends AdminHandoverPlanInput {
  utility_seeker: number
  utility_finder: number
  round_agreed: number
  finder_confirmed: boolean
  seeker_confirmed: boolean
  updated_at: string
}

export interface NegotiationSessionDTO {
  id: number
  lost_item_id: number
  found_item_id: number
  seeker_id: number
  finder_id: number
  state: NegotiationState
  match_score: number
  match_breakdown: MatchBreakdownDTO
  verification_score: number
  risk_score: number
  evidence_attempt_count: number
  arbiter_decision: ArbiterDecision | null
  admin_decision: AdminDecision | null
  admin_note: string
  decision_reason: string
  round_count: number
  created_at: string
  updated_at: string
  challenges: ChallengePublicDTO[]
  handover_plan: HandoverPlanDTO | null
  agent_messages: AgentMessageDTO[]
}

export interface AdminDecisionRequest {
  decision: AdminDecision
  note?: string
  handover_plan?: AdminHandoverPlanInput | null
}

export interface NotificationDTO {
  id: number
  user_id: number
  negotiation_id: number | null
  category: 'match_found' | 'negotiation_update' | 'escalation' | 'handover'
  title: string
  body: string
  is_read: boolean
  created_at: string
}

export interface NotificationListDTO {
  items: NotificationDTO[]
  unread_count: number
}

export interface StatsOverviewDTO {
  total_items: number
  open_lost: number
  open_found: number
  total_negotiations: number
  approved_or_completed: number
  recovery_rate: number
  avg_bargain_rounds: number
}
