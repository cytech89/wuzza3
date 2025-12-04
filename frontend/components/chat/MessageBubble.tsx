import React from 'react';
import { View, Text, Image, StyleSheet } from 'react-native';
import { format } from 'date-fns';
import { Avatar } from '../ui/Avatar';

interface MessageBubbleProps {
  message: {
    id: string;
    content: string;
    image?: string;
    timestamp: string;
    sender?: {
      username: string;
      profile_picture?: string;
    };
  };
  isOwn: boolean;
  showAvatar?: boolean;
}

export const MessageBubble: React.FC<MessageBubbleProps> = ({ message, isOwn, showAvatar = true }) => {
  return (
    <View style={[styles.container, isOwn && styles.ownContainer]}>
      {!isOwn && showAvatar && (
        <Avatar uri={message.sender?.profile_picture} name={message.sender?.username || 'User'} size={32} />
      )}
      <View style={[styles.bubble, isOwn ? styles.ownBubble : styles.otherBubble]}>
        {!isOwn && showAvatar && <Text style={styles.username}>{message.sender?.username}</Text>}
        {message.image && (
          <Image source={{ uri: message.image }} style={styles.image} resizeMode="cover" />
        )}
        <Text style={styles.content}>{message.content}</Text>
        <Text style={styles.timestamp}>
          {format(new Date(message.timestamp), 'h:mm a')}
        </Text>
      </View>
      {isOwn && showAvatar && <View style={styles.spacer} />}
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    flexDirection: 'row',
    marginVertical: 4,
    paddingHorizontal: 16,
    alignItems: 'flex-end',
  },
  ownContainer: {
    justifyContent: 'flex-end',
  },
  bubble: {
    maxWidth: '70%',
    borderRadius: 16,
    padding: 12,
    marginHorizontal: 8,
  },
  ownBubble: {
    backgroundColor: '#7c3aed',
    borderBottomRightRadius: 4,
  },
  otherBubble: {
    backgroundColor: '#1f2937',
    borderBottomLeftRadius: 4,
  },
  username: {
    fontSize: 12,
    fontWeight: '600',
    color: '#9ca3af',
    marginBottom: 4,
  },
  content: {
    fontSize: 16,
    color: '#fff',
    lineHeight: 20,
  },
  timestamp: {
    fontSize: 10,
    color: '#9ca3af',
    marginTop: 4,
    alignSelf: 'flex-end',
  },
  image: {
    width: 200,
    height: 200,
    borderRadius: 8,
    marginBottom: 8,
  },
  spacer: {
    width: 32,
  },
});