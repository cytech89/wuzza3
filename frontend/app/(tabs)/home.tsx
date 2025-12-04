import React, { useState, useEffect } from 'react';
import {
  View,
  Text,
  StyleSheet,
  FlatList,
  TouchableOpacity,
  ActivityIndicator,
  RefreshControl,
} from 'react-native';
import { useRouter } from 'expo-router';
import { Ionicons } from '@expo/vector-icons';
import { api } from '../../utils/api';
import { useAuthStore } from '../../stores/authStore';
import { useSocketStore } from '../../stores/socketStore';

export default function HomeScreen() {
  const router = useRouter();
  const token = useAuthStore((state) => state.token);
  const connectSocket = useSocketStore((state) => state.connect);
  const socket = useSocketStore((state) => state.socket);
  
  const [chatrooms, setChatrooms] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [filter, setFilter] = useState<'all' | 'regional' | 'province'>('all');

  useEffect(() => {
    if (token) {
      api.setToken(token);
      if (!socket) {
        connectSocket(token);
      }
    }
    loadChatrooms();
  }, []);

  const loadChatrooms = async () => {
    try {
      const response = await api.getChatrooms();
      setChatrooms(response.chatrooms);
    } catch (error) {
      console.error('Failed to load chatrooms:', error);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  const onRefresh = () => {
    setRefreshing(true);
    loadChatrooms();
  };

  const filteredChatrooms = chatrooms.filter((room) => {
    if (filter === 'all') return true;
    return room.type === filter;
  });

  const getRegionColor = (region?: string) => {
    switch (region) {
      case 'Luzon':
        return '#3b82f6';
      case 'Visayas':
        return '#10b981';
      case 'Mindanao':
        return '#f59e0b';
      default:
        return '#7c3aed';
    }
  };

  const renderChatroom = ({ item }: { item: any }) => (
    <TouchableOpacity
      style={styles.chatroomCard}
      onPress={() => router.push(`/chatroom/${item.id}`)}
      activeOpacity={0.7}
    >
      <View style={[styles.chatroomIcon, { backgroundColor: getRegionColor(item.region) }]}>
        <Ionicons name="chatbubbles" size={24} color="#fff" />
      </View>
      <View style={styles.chatroomInfo}>
        <Text style={styles.chatroomName}>{item.name}</Text>
        <Text style={styles.chatroomDescription} numberOfLines={1}>
          {item.description || `Chat for ${item.name}`}
        </Text>
        {item.region && (
          <View style={styles.regionTag}>
            <Text style={styles.regionText}>{item.region}</Text>
          </View>
        )}
      </View>
      <Ionicons name="chevron-forward" size={20} color="#6b7280" />
    </TouchableOpacity>
  );

  if (loading) {
    return (
      <View style={styles.centerContainer}>
        <ActivityIndicator size="large" color="#7c3aed" />
      </View>
    );
  }

  return (
    <View style={styles.container}>
      <View style={styles.filterContainer}>
        <TouchableOpacity
          style={[styles.filterButton, filter === 'all' && styles.filterButtonActive]}
          onPress={() => setFilter('all')}
        >
          <Text style={[styles.filterText, filter === 'all' && styles.filterTextActive]}>All</Text>
        </TouchableOpacity>
        <TouchableOpacity
          style={[styles.filterButton, filter === 'regional' && styles.filterButtonActive]}
          onPress={() => setFilter('regional')}
        >
          <Text style={[styles.filterText, filter === 'regional' && styles.filterTextActive]}>Regional</Text>
        </TouchableOpacity>
        <TouchableOpacity
          style={[styles.filterButton, filter === 'province' && styles.filterButtonActive]}
          onPress={() => setFilter('province')}
        >
          <Text style={[styles.filterText, filter === 'province' && styles.filterTextActive]}>Province</Text>
        </TouchableOpacity>
      </View>

      <FlatList
        data={filteredChatrooms}
        renderItem={renderChatroom}
        keyExtractor={(item) => item.id}
        contentContainerStyle={styles.listContent}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor="#7c3aed" />}
        ListEmptyComponent={
          <View style={styles.emptyContainer}>
            <Ionicons name="chatbubbles-outline" size={64} color="#4b5563" />
            <Text style={styles.emptyText}>No chatrooms found</Text>
          </View>
        }
      />
    </View>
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
  filterContainer: {
    flexDirection: 'row',
    padding: 16,
    gap: 8,
  },
  filterButton: {
    paddingVertical: 8,
    paddingHorizontal: 16,
    borderRadius: 20,
    backgroundColor: '#1f2937',
    borderWidth: 1,
    borderColor: '#374151',
  },
  filterButtonActive: {
    backgroundColor: '#7c3aed',
    borderColor: '#7c3aed',
  },
  filterText: {
    color: '#9ca3af',
    fontSize: 14,
    fontWeight: '500',
  },
  filterTextActive: {
    color: '#fff',
  },
  listContent: {
    padding: 16,
  },
  chatroomCard: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#111827',
    borderRadius: 12,
    padding: 16,
    marginBottom: 12,
    borderWidth: 1,
    borderColor: '#1f2937',
  },
  chatroomIcon: {
    width: 48,
    height: 48,
    borderRadius: 24,
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: 12,
  },
  chatroomInfo: {
    flex: 1,
  },
  chatroomName: {
    fontSize: 16,
    fontWeight: '600',
    color: '#fff',
    marginBottom: 4,
  },
  chatroomDescription: {
    fontSize: 14,
    color: '#9ca3af',
    marginBottom: 4,
  },
  regionTag: {
    alignSelf: 'flex-start',
    backgroundColor: '#1f2937',
    paddingHorizontal: 8,
    paddingVertical: 2,
    borderRadius: 4,
    marginTop: 4,
  },
  regionText: {
    fontSize: 10,
    color: '#9ca3af',
    fontWeight: '500',
  },
  emptyContainer: {
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 60,
  },
  emptyText: {
    fontSize: 16,
    color: '#6b7280',
    marginTop: 12,
  },
});