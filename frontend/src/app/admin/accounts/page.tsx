"use client";

import { AdminAccountsView } from "@/components/admin-accounts-view";

/**
 * Static-export friendly page for the ops-face account governance view
 * (change account-governance). Deliberately not wrapped in SessionGate:
 * this page only uses the admin token and never redirects to the business login.
 */
export default function AdminAccountsPage() {
  return <AdminAccountsView />;
}
