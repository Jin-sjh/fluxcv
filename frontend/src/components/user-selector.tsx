"use client";

/**
 * 用户选择器组件
 * 允许用户选择已有数据或创建新用户
 */

import { useState, useEffect } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
  DialogFooter,
  DialogDescription,
} from "@/components/ui/dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  User,
  Plus,
  Trash2,
  Check,
  Users,
} from "lucide-react";
import {
  getAllUserIds,
  getUserSummary,
  createNewUser,
  deleteUserData,
  getCurrentUserId,
  setCurrentUserId,
  loadUserData,
  UserData,
} from "@/lib/storage";
import { apiClient } from "@/lib/api-client";

interface UserSelectorProps {
  onUserChange?: (userId: string, userData: UserData) => void;
  currentUserId?: string;
}

export function UserSelector({ onUserChange, currentUserId: propUserId }: UserSelectorProps) {
  const [users, setUsers] = useState<Awaited<ReturnType<typeof getUserSummary>>[]>([]);
  const [currentUserId, setCurrentUserIdState] = useState<string>(propUserId || "");
  const [isOpen, setIsOpen] = useState(false);
  const [isDeleteConfirmOpen, setIsDeleteConfirmOpen] = useState(false);
  const [userToDelete, setUserToDelete] = useState<string | null>(null);
  const [newUserName, setNewUserName] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  // 加载用户列表
  useEffect(() => {
    loadUsersFromBackend();
    if (!propUserId) {
      const savedUserId = getCurrentUserId();
      if (savedUserId) {
        setCurrentUserIdState(savedUserId);
      }
    }
  }, [propUserId]);

  const loadUsersFromBackend = async () => {
    setIsLoading(true);
    try {
      const userIds = await getAllUserIds();
      const summaries = await Promise.all(userIds.map(id => getUserSummary(id)));
      // 按是否有数据排序，有数据的排在前面
      summaries.sort((a, b) => {
        if (a.has_data !== b.has_data) return b.has_data ? 1 : -1;
        return a.name.localeCompare(b.name);
      });
      setUsers(summaries);
    } catch (error) {
      console.error("Failed to load users:", error);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSwitchUser = async (userId: string) => {
    setCurrentUserId(userId);
    setCurrentUserIdState(userId);
    const userData = await loadUserData(userId);
    onUserChange?.(userId, userData);
    setIsOpen(false);
  };

  const handleCreateUser = async () => {
    const userId = await createNewUser(newUserName);
    setNewUserName("");
    await loadUsersFromBackend();
    await handleSwitchUser(userId);
  };

  const confirmDeleteUser = (userId: string) => {
    setUserToDelete(userId);
    setIsDeleteConfirmOpen(true);
  };

  const handleDeleteUser = async () => {
    if (!userToDelete) return;

    try {
      await deleteUserData(userToDelete);
      await loadUsersFromBackend();

      if (currentUserId === userToDelete) {
        const remainingUsers = users.filter(u => u.user_id !== userToDelete);
        if (remainingUsers.length > 0) {
          await handleSwitchUser(remainingUsers[0].user_id);
        } else {
          const newId = await createNewUser();
          await handleSwitchUser(newId);
        }
      }
    } catch (error) {
      console.error("Failed to delete user:", error);
    }

    setIsDeleteConfirmOpen(false);
    setUserToDelete(null);
  };

  const currentUser = users.find(u => u.user_id === currentUserId);

  return (
    <Dialog open={isOpen} onOpenChange={setIsOpen}>
      <DialogTrigger asChild>
        <Button variant="outline" className="gap-2">
          <User className="w-4 h-4" />
          {currentUser ? (
            <span className="max-w-[150px] truncate">
              {currentUser.name || "未命名用户"}
            </span>
          ) : (
            "选择用户"
          )}
        </Button>
      </DialogTrigger>
      <DialogContent className="max-w-md max-h-[80vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Users className="w-5 h-5" />
            用户管理
          </DialogTitle>
        </DialogHeader>

        {/* 当前用户 */}
        {currentUser && (
          <div className="bg-blue-50 p-4 rounded-lg">
            <p className="text-sm text-blue-600 mb-1">当前用户</p>
            <div className="flex items-center justify-between">
              <div>
                <p className="font-semibold">{currentUser.name || "未命名用户"}</p>
                <p className="text-xs text-slate-500">{currentUser.user_id}</p>
              </div>
              <Check className="w-5 h-5 text-blue-600" />
            </div>
            <div className="flex gap-2 mt-2 text-xs text-slate-600">
              {currentUser.exp_count > 0 && (
                <span>💼 {currentUser.exp_count}段经历</span>
              )}
              {currentUser.edu_count > 0 && (
                <span>🎓 {currentUser.edu_count}条教育</span>
              )}
              {currentUser.honor_count > 0 && (
                <span>🏆 {currentUser.honor_count}个荣誉</span>
              )}
            </div>
          </div>
        )}

        {/* 用户列表 */}
        <div className="space-y-2">
          <p className="text-sm font-medium text-slate-700">其他用户</p>
          {users
            .filter((u) => u.user_id !== currentUserId)
            .map((user) => (
              <Card key={user.user_id} className="p-3">
                <div className="flex items-center justify-between">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-medium truncate">
                        {user.name || "未命名用户"}
                      </span>
                      {!user.has_data && (
                        <Badge variant="secondary" className="text-xs">
                          空
                        </Badge>
                      )}
                    </div>
                    <p className="text-xs text-slate-500 truncate">
                      {user.user_id}
                    </p>
                    <div className="flex gap-2 mt-1 text-xs text-slate-600">
                      {user.exp_count > 0 && <span>💼 {user.exp_count}</span>}
                      {user.edu_count > 0 && <span>🎓 {user.edu_count}</span>}
                    </div>
                  </div>
                  <div className="flex items-center gap-1">
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => handleSwitchUser(user.user_id)}
                    >
                      切换
                    </Button>
                    <Button
                      size="sm"
                      variant="ghost"
                      className="text-red-600 hover:text-red-700"
                      onClick={() => confirmDeleteUser(user.user_id)}
                    >
                      <Trash2 className="w-4 h-4" />
                    </Button>
                  </div>
                </div>
              </Card>
            ))}

          {users.filter((u) => u.user_id !== currentUserId).length === 0 && (
            <p className="text-sm text-slate-500 text-center py-4">
              暂无其他用户
            </p>
          )}
        </div>

        {/* 创建新用户 */}
        <div className="border-t pt-4">
          <p className="text-sm font-medium text-slate-700 mb-2">创建新用户</p>
          <div className="flex gap-2">
            <Input
              placeholder="输入姓名或标识（可选）"
              value={newUserName}
              onChange={(e) => setNewUserName(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleCreateUser()}
            />
            <Button onClick={handleCreateUser}>
              <Plus className="w-4 h-4" />
            </Button>
          </div>
        </div>
      </DialogContent>

      {/* 删除确认对话框 */}
      <Dialog open={isDeleteConfirmOpen} onOpenChange={setIsDeleteConfirmOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>确认删除用户</DialogTitle>
            <DialogDescription>
              此操作将永久删除该用户的所有数据，包括个人信息、经历、教育背景等，无法恢复。
            </DialogDescription>
          </DialogHeader>
          <div className="py-4">
            <p className="text-sm text-slate-600">
              您确定要删除用户 <strong>{users.find(u => u.user_id === userToDelete)?.name || "未命名用户"}</strong> 吗？
            </p>
          </div>
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setIsDeleteConfirmOpen(false)}
            >
              取消
            </Button>
            <Button
              variant="destructive"
              onClick={handleDeleteUser}
            >
              删除
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Dialog>
  );
}

// 简化的用户切换器（用于侧边栏）
export function UserSwitcher({ onUserChange }: { onUserChange?: (userId: string, userData: UserData) => void }) {
  const [users, setUsers] = useState<Awaited<ReturnType<typeof getUserSummary>>[]>([]);
  const [currentUserId, setCurrentUserIdState] = useState<string>("");

  useEffect(() => {
    loadUsers();
    const savedUserId = getCurrentUserId();
    if (savedUserId) {
      setCurrentUserIdState(savedUserId);
    }
  }, []);

  const loadUsers = async () => {
    const userIds = await getAllUserIds();
    const summaries = await Promise.all(userIds.map(id => getUserSummary(id)));
    setUsers(summaries);
  };

  const handleSwitchUser = async (userId: string) => {
    setCurrentUserId(userId);
    setCurrentUserIdState(userId);
    const userData = await loadUserData(userId);
    onUserChange?.(userId, userData);
  };

  const handleCreateUser = async () => {
    const userId = await createNewUser();
    await loadUsers();
    await handleSwitchUser(userId);
  };

  const currentUser = users.find((u) => u.user_id === currentUserId);
  const otherUsers = users.filter((u) => u.user_id !== currentUserId);

  return (
    <div className="space-y-3">
      {currentUser && (
        <div>
          <p className="text-sm text-slate-500 mb-1">当前用户</p>
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 bg-blue-100 rounded-full flex items-center justify-center">
              <User className="w-4 h-4 text-blue-600" />
            </div>
            <div>
              <p className="font-medium text-sm">
                {currentUser.name || "未命名用户"}
              </p>
              <p className="text-xs text-slate-500">{currentUser.user_id}</p>
            </div>
          </div>
        </div>
      )}

      {otherUsers.length > 0 && (
        <div>
          <p className="text-sm text-slate-500 mb-1">切换到</p>
          <Select
            value=""
            onValueChange={handleSwitchUser}
          >
            <SelectTrigger className="w-full">
              <SelectValue placeholder="选择其他用户..." />
            </SelectTrigger>
            <SelectContent>
              {otherUsers.map((user) => (
                <SelectItem key={user.user_id} value={user.user_id}>
                  {user.name || "未命名用户"} ({user.user_id.slice(-8)})
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      )}

      <Button
        variant="outline"
        size="sm"
        className="w-full"
        onClick={handleCreateUser}
      >
        <Plus className="w-4 h-4 mr-1" />
        创建新用户
      </Button>
    </div>
  );
}

export default UserSelector;
