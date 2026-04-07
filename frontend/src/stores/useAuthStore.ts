/** src/stores/useAuthStore.ts — 全局用户状态 */
import { create } from 'zustand'
import type { User } from '../api/auth'

interface AuthState {
  user: User | null
  setUser: (u: User | null) => void
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  setUser: (user) => set({ user }),
}))
