import React, { useState, useEffect, useRef } from 'react';
import {
  View,
  Text,
  StyleSheet,
  FlatList,
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
} from 'react-native';
import { useLocalSearchParams, useRouter, Stack } from 'expo-router';
import { MessageBubble } from '../../components/chat/MessageBubble';
import { MessageInput } from '../../components/chat/MessageInput';
import { api } from '../../utils/api';
import { useAuthStore } from '../../stores/authStore';
import { useChatStore } from '../../stores/chatStore';
import { useSocketStore } from '../../stores/socketStore';

export default function ChatroomScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const user = useAuthStore((state) => state.user);
  const socket = useSocketStore((state) => state.socket);
  const { messages, addMessage, setMessages } = useChatStore();
  
  const [chatroom, setChatroom] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const flatListRef = useRef<FlatList>(null);

  useEffect(() => {
    if (!id) return;
    
    loadChatroom();
    
    // Join socket room
    if (socket) {
      socket.emit('join_room', { chatroom_id: id });
      
      // Listen for new messages
      socket.on('new_message', handleNewMessage);
      
      return () => {
        socket.emit('leave_room', { chatroom_id: id });
        socket.off('new_message', handleNewMessage);
      };
    }
  }, [id, socket]);

  const loadChatroom = async () => {
    if (!id) return;
    
    try {
      const response = await api.getChatroom(id);
      setChatroom(response.chatroom);
      setMessages(id, response.recent_messages);
    } catch (error) {
      console.error('Failed to load chatroom:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleNewMessage = (message: any) => {
    if (id && message.chatroom_id === id) {
      addMessage(id, message);
      setTimeout(() => {
        flatListRef.current?.scrollToEnd({ animated: true });
      }, 100);
    }
  };

  const handleSendMessage = async (content: string) => {
    if (!id || !user) return;

    try {
      // Send via socket for real-time
      if (socket && socket.connected) {
        socket.emit('send_message', {
          chatroom_id: id,
          sender_id: user.id,
          content,
        });
      } else {
        // Fallback to HTTP
        await api.sendMessage({
          chatroom_id: id,
          content,
        });
        loadChatroom(); // Reload to get new message
      }
    } catch (error) {
      console.error('Failed to send message:', error);
    }
  };

  if (loading) {
    return (
      <View style={styles.centerContainer}>
        <ActivityIndicator size="large" color="#7c3aed" />
      </View>
    );
  }

  if (!chatroom) {
    return (
      <View style={styles.centerContainer}>
        <Text style={styles.errorText}>Chatroom not found</Text>
      </View>
    );
  }

  const chatroomMessages = messages[id] || [];

  return (
    <>
      <Stack.Screen options={{ title: chatroom.name }} />
      <KeyboardAvoidingView
        style={styles.container}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
        keyboardVerticalOffset={Platform.OS === 'ios' ? 90 : 0}
      >
        <FlatList
          ref={flatListRef}
          data={chatroomMessages}
          renderItem={({ item }) => (
            <MessageBubble
              message={item}
              isOwn={item.sender_id === user?.id}
              showAvatar={true}
            />
          )}
          keyExtractor={(item) => item.id}
          contentContainerStyle={styles.messageList}
          onContentSizeChange={() => flatListRef.current?.scrollToEnd({ animated: false })}
          ListEmptyComponent={
            <View style={styles.emptyContainer}>
              <Text style={styles.emptyText}>No messages yet</Text>
              <Text style={styles.emptySubtext}>Be the first to send a message!</Text>
            </View>
          }
        />
        <MessageInput onSend={handleSendMessage} />
      </KeyboardAvoidingView>
    </>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0c0c0c',
  },
  centerContainer: {
    flex: 1,
    backgroundColor: '#0c0c0c',
    justifyContent: 'center',
    alignItems: 'center',
  },
  messageList: {
    paddingVertical: 16,
  },
  emptyContainer: {
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 60,
  },
  emptyText: {
    fontSize: 18,
    color: '#fff',
    fontWeight: '600',
  },
  emptySubtext: {
    fontSize: 14,
    color: '#6b7280',
    marginTop: 8,
  },
  errorText: {
    fontSize: 16,
    color: '#ef4444',
  },
});