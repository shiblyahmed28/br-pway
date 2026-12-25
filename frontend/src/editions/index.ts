// BR edition: the app shell is BrShell (CR-107 slot) and the set-password page is public (CR-108, UPSTREAM-002).
// This file is BR's own (merge=ours in .gitattributes).
import type { RouteObject } from 'react-router';
import { BrShell } from '@/layouts/br/BrShell';

export const Shell = BrShell;

export const publicRoutes: RouteObject[] = [
  { path: '/m/start', lazy: () => import('@/features/br-mobile/StartRoute') },
  { path: '/br/set-password', lazy: () => import('@/features/br-comms/SetPasswordRoute') },
  { path: '/br/set-password/:token', lazy: () => import('@/features/br-comms/SetPasswordRoute') },
];
