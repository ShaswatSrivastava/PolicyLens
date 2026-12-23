export type Language =
  | "en"
  | "hi"
  | "bn"
  | "te"
  | "mr"
  | "ta"
  | "gu"
  | "kn"
  | "ml"
  | "pa"
  | "or"
  | "as"
  | "ur";

export interface UserProfile {
  age?: number | null;
  annual_income?: number | null;
  state?: string | null;
  district?: string | null;
  occupation?: string | null;
  employment_status?: string | null;
  education?: string | null;
  gender?: string | null;
  social_category?: string | null;
  disability_status?: boolean | null;
  marital_status?: string | null;
  land_ownership?: boolean | null;
  is_income_tax_payer?: boolean | null;
  owns_pucca_house?: boolean | null;
  extra_attributes?: Record<string, unknown>;
}

export interface User {
  id: number;
  name: string;
  email: string;
  preferred_language: Language;
  role: string;
  created_at: string;
  profile?: UserProfile | null;
  profile_completion: number;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface RequiredDocument {
  id: number;
  scheme_id: string;
  document_name: string;
  document_name_hi: string;
  description: string;
  is_mandatory: boolean;
  condition_note?: string | null;
}

export interface EligibilityRuleOut {
  id: number;
  scheme_id: string;
  rule_definition: Record<string, unknown>;
  rule_source: string;
  verification_status: string;
  last_verified_at: string;
}

export interface SchemeSummary {
  id: string;
  name: string;
  name_hi: string;
  short_description: string;
  short_description_hi: string;
  department: string;
  government_level: string;
  state_name: string;
  category: string;
  benefit_type: string;
  target_beneficiaries: string;
  benefits: string;
  benefits_hi: string;
  eligibility_summary: string;
  eligibility_summary_hi: string;
  official_url: string;
  status: string;
  is_featured: boolean;
  last_verified_at: string;
  required_documents?: RequiredDocument[];
}

export interface SchemeDetail extends SchemeSummary {
  description: string;
  description_hi: string;
  exclusion_summary: string[];
  application_process: string[];
  important_dates: string;
  required_documents: RequiredDocument[];
  eligibility_rule?: EligibilityRuleOut | null;
  related_schemes: SchemeSummary[];
}

export type EligibilityStatus =
  | "ELIGIBLE"
  | "POTENTIALLY_ELIGIBLE"
  | "NEEDS_VERIFICATION"
  | "NOT_ELIGIBLE";

export interface SchemeEligibilityResult {
  scheme_id: string;
  scheme_name: string;
  scheme_name_hi: string;
  category: string;
  benefits: string;
  status: EligibilityStatus;
  conditions_passed: string[];
  conditions_failed: string[];
  missing_information: string[];
  exclusions_triggered: string[];
  explanation: string;
  ai_explanation?: string | null;
  required_documents: RequiredDocument[];
  official_url: string;
  rule_source: string;
  verification_status: string;
  last_verified_at: string;
  disclaimer: string;
}

export interface EligibilityCheckResponse {
  checked_at: string;
  language: Language;
  total_evaluated: number;
  eligible: SchemeEligibilityResult[];
  potentially_eligible: SchemeEligibilityResult[];
  needs_verification?: SchemeEligibilityResult[];
  not_eligible: SchemeEligibilityResult[];
}

export interface ChecklistItem {
  document_id: number;
  document_name: string;
  document_name_hi: string;
  description: string;
  is_mandatory: boolean;
  condition_note?: string | null;
  completed: boolean;
}

export interface Checklist {
  id: number;
  user_id: number;
  scheme_id: string;
  scheme_name?: string | null;
  scheme_name_hi?: string | null;
  official_url?: string | null;
  application_process: string[];
  items: ChecklistItem[];
  progress: number;
  notes?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ChatCitation {
  scheme_id?: string | null;
  scheme_name?: string | null;
  document_name: string;
  source_url: string;
  page_number?: number | null;
  last_verified_at?: string | null;
  snippet: string;
}

export interface FollowUpOption {
  label: string;
  label_hi?: string;
  value: unknown;
}

export interface FollowUpQuestion {
  id: string;
  scheme_id: string;
  field: string;
  question: string;
  question_hi?: string;
  options: FollowUpOption[];
}

export interface ConditionEvidence {
  condition: string;
  document_name: string;
  page_number?: number | null;
  quoted_passage: string;
  source_url: string;
}

export interface ChatSchemeCard {
  id: string;
  name: string;
  name_hi: string;
  category: string;
  intent_sector?: string | null;
  benefits: string;
  official_url: string;
  eligibility_status?: string | null;
  recommended_action?: string | null;
  verification_portal?: string | null;
  missing_count?: number;
  missing_information?: string[];
  evidence?: ChatCitation[];
  condition_evidence?: ConditionEvidence[];
}

export interface LiveGovResult {
  title: string;
  official_url: string;
  domain: string;
  snippet: string;
  raw_text_for_ingest?: string;
  verified_domain?: boolean;
}

export interface BulkImportResponse {
  source_name: string;
  total_rows: number;
  imported_count: number;
  skipped_count: number;
  failed_count: number;
  total_chunks_indexed: number;
  total_schemes_in_db: number;
  total_kb_docs_in_db: number;
  items: Array<{
    row?: number;
    scheme_id?: string;
    name?: string;
    url?: string;
    status: string;
    parser_mode?: string;
    chunks_indexed?: number;
    error?: string;
  }>;
}

export interface CatalogStats {
  total_schemes: number;
  central_schemes: number;
  state_schemes: number;
  states_covered: string[];
  categories: string[];
  total_kb_documents: number;
  chroma_chunks: number;
}

export interface ChatResponse {
  conversation_id: string;
  language: Language;
  intent: string;
  reply: string;
  scheme_cards: ChatSchemeCard[];
  citations: ChatCitation[];
  eligibility_results: Array<Record<string, unknown>>;
  other_opportunities?: Array<Record<string, unknown>>;
  categorized_recommendations?: Record<string, Array<Record<string, unknown>>>;
  followup_questions?: FollowUpQuestion[];
  live_gov_results?: LiveGovResult[];
  ai_mode: string;
  gemini_configured?: boolean;
  created_at: string;
}

export interface ChatConversationSummary {
  conversation_id: string;
  title: string;
  last_message_at: string;
  message_count: number;
}
