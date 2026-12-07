import { defineStore } from 'pinia'
import { api } from '../api'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: localStorage.getItem('dm_token') || '',
    user: null,
  }),
  getters: {
    isLoggedIn: (state) => Boolean(state.token),
    displayName: (state) => state.user?.username || '未登录',
  },
  actions: {
    async login(username, password) {
      const { data } = await api.login(username, password)
      this.token = data.access_token
      localStorage.setItem('dm_token', data.access_token)
      await this.fetchMe()
    },
    async fetchMe() {
      const { data } = await api.me()
      this.user = data
    },
    logout() {
      this.token = ''
      this.user = null
      localStorage.removeItem('dm_token')
    },
  },
})
