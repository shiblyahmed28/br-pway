// Edition hooks (CR-107, CR-108). An edition built on Smart Inventory (e.g. BR) replaces THIS file.
// Plain Smart Inventory uses its own AppShell and has no extra public pages.
import type { RouteObject } from 'react-router';
import { AppShell } from '@/layouts/AppShell';

export const Shell = AppShell;

/** Pages a person reaches before they can sign in (for example "choose a password"). Added next to `/signin-callback`. */
export const publicRoutes: RouteObject[] = [];
