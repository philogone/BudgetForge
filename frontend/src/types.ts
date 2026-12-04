export type Basis = "ht" | "ttc";
export type Status = "PREVISIONNEL" | "ENGAGE" | "FACTURE";
export type Role = "ADMIN_GESTIONNAIRE" | "LECTEUR";

export interface User { id: number; email: string; full_name: string; role: Role; active: boolean }
export interface Amounts { ht: string; tva: string; ttc: string }
export interface ByBasis { ht: string; ttc: string }
export interface Node {
  id: number | null; name: string; active: boolean; level: number; allocated: string;
  forecast: Amounts; engaged: Amounts; invoiced: Amounts;
  remaining_to_commit: ByBasis; remaining_to_pay: Amounts; consumption_rate: ByBasis;
  children: Node[];
}
export interface Attachment { id: number; original_name: string; sha256: string; size: number; created_at: string; duplicate_of_expense_id?: number | null }
export interface Expense {
  id: number; year: number; category_id: number; category: string; subcategory_id: number; subcategory: string;
  label: string; supplier: string; expense_date: string; invoice_number: string; comment: string; status: Status;
  montant_ht: string; taux_tva: string; montant_tva: string; montant_ttc: string; has_pdf: boolean; attachments: Attachment[];
}
export interface Dashboard {
  year: number; basis: Basis;
  kpis: { allocated: string; engaged: string; invoiced: string; remaining_to_commit: string; remaining_to_pay: string;
          consumption_rate: string; total_vat_engaged: string; total_vat_invoiced: string };
  categories: Node[];
  monthly: { month: number; engaged: string; invoiced: string }[];
  overruns: { category: string; subcategory: string; allocated: string; engaged: string; overrun: string }[];
  missing_proofs: { expense_id: number; label: string; supplier: string; invoice_number: string; amount: string }[];
}
export interface ApiKey { id: number; name: string; prefix: string; active: boolean; created_at: string; last_used_at: string | null; revoked_at: string | null; key?: string }

export const STATUS_LABEL: Record<Status, string> = { PREVISIONNEL: "Prévisionnel", ENGAGE: "Engagé", FACTURE: "Facturé" };
