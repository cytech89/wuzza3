import Constants from 'expo-constants';

const API_URL = Constants.expoConfig?.extra?.EXPO_PUBLIC_BACKEND_URL || 'http://localhost:8001';
const API_BASE = `${API_URL}/api`;

export class ApiClient {
  private token: string | null = null;

  setToken(token: string | null) {
    this.token = token;
  }

  private async request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
    const headers: HeadersInit = {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    };

    if (this.token) {
      headers['Authorization'] = `Bearer ${this.token}`;
    }

    const response = await fetch(`${API_BASE}${endpoint}`, {
      ...options,
      headers,
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'An error occurred' }));
      throw new Error(error.detail || 'An error occurred');
    }

    return response.json();
  }

  // Auth
  async register(email: string, password: string, username: string) {
    return this.request<{ user: any; token: string }>('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, password, username }),
    });
  }

  async login(email: string, password: string) {
    return this.request<{ user: any; token: string }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
  }

  async getMe() {
    return this.request<any>('/auth/me');
  }

  async updateProfile(data: { username?: string; bio?: string; profile_picture?: string }) {
    return this.request<any>('/auth/profile', {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  }

  // Chatrooms
  async getChatrooms() {
    return this.request<{ chatrooms: any[] }>('/chatrooms');
  }

  async getChatroom(id: string) {
    return this.request<{ chatroom: any; recent_messages: any[] }>(`/chatrooms/${id}`);
  }

  async createChatroom(data: any) {
    return this.request<any>('/chatrooms', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async joinChatroom(id: string) {
    return this.request<{ success: boolean }>(`/chatrooms/${id}/join`, {
      method: 'POST',
    });
  }

  async getChatroomMessages(id: string, skip: number = 0, limit: number = 50) {
    return this.request<{ messages: any[] }>(`/chatrooms/${id}/messages?skip=${skip}&limit=${limit}`);
  }

  // Messages
  async sendMessage(data: { chatroom_id?: string; receiver_id?: string; content: string; image?: string }) {
    return this.request<any>('/messages', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async getDirectMessages(userId: string, skip: number = 0, limit: number = 50) {
    return this.request<{ messages: any[] }>(`/messages/dm/${userId}?skip=${skip}&limit=${limit}`);
  }

  // Users
  async searchUsers(query: string) {
    return this.request<{ users: any[] }>(`/users/search?q=${encodeURIComponent(query)}`);
  }

  async getFriends() {
    return this.request<{ friends: any[] }>('/users/friends');
  }

  async addFriend(userId: string) {
    return this.request<{ success: boolean }>(`/users/${userId}/friend`, {
      method: 'POST',
    });
  }

  async blockUser(userId: string) {
    return this.request<{ success: boolean }>(`/users/${userId}/block`, {
      method: 'POST',
    });
  }

  // Moderation
  async createReport(data: { reported_user_id: string; reason: string; chatroom_id?: string; message_id?: string }) {
    return this.request<any>('/moderation/reports', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }
}

export const api = new ApiClient();