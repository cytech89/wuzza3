import { create } from 'zustand';

interface Message {
  id: string;
  sender_id: string;
  sender?: {
    id: string;
    username: string;
    profile_picture?: string;
  };
  content: string;
  image?: string;
  timestamp: string;
  is_pinned?: boolean;
}

interface ChatState {
  messages: Record<string, Message[]>;
  addMessage: (chatroomId: string, message: Message) => void;
  setMessages: (chatroomId: string, messages: Message[]) => void;
  clearMessages: (chatroomId: string) => void;
}

export const useChatStore = create<ChatState>((set) => ({
  messages: {},
  
  addMessage: (chatroomId, message) =>
    set((state) => ({
      messages: {
        ...state.messages,
        [chatroomId]: [...(state.messages[chatroomId] || []), message],
      },
    })),
  
  setMessages: (chatroomId, messages) =>
    set((state) => ({
      messages: {
        ...state.messages,
        [chatroomId]: messages,
      },
    })),
  
  clearMessages: (chatroomId) =>
    set((state) => {
      const newMessages = { ...state.messages };
      delete newMessages[chatroomId];
      return { messages: newMessages };
    }),
}));