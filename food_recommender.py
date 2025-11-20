import torch
import torch.nn as nn
import torch.nn.functional as F
import numpy as np

class FoodRecommenderModel(nn.Module):
    def __init__(self, n_foods, n_user_features, embedding_dim=64):
        """
        初始化食物推荐模型
        Args:
            n_foods: 食物数量
            n_user_features: 用户特征维度
            embedding_dim: 嵌入维度
        """
        super(FoodRecommenderModel, self).__init__()
        
        # 食物嵌入层
        self.food_embedding = nn.Embedding(n_foods, embedding_dim)
        
        # 用户特征处理层
        self.user_fc = nn.Linear(n_user_features, embedding_dim)
        
        # 预测层
        self.fc1 = nn.Linear(embedding_dim * 2, 128)
        self.fc2 = nn.Linear(128, 64)
        self.fc3 = nn.Linear(64, 1)
        
        self.dropout = nn.Dropout(0.2)
        
    def forward(self, food_idx, user_features):
        """
        前向传播
        Args:
            food_idx: 食物ID
            user_features: 用户特征
        Returns:
            推荐分数
        """
        # 获取食物嵌入
        food_emb = self.food_embedding(food_idx)
        
        # 处理用户特征
        user_emb = self.user_fc(user_features)
        
        # 连接食物嵌入和用户嵌入
        combined = torch.cat([food_emb, user_emb], dim=1)
        
        # 通过全连接层
        x = F.relu(self.fc1(combined))
        x = self.dropout(x)
        x = F.relu(self.fc2(x))
        x = self.dropout(x)
        x = self.fc3(x)
        
        return torch.sigmoid(x)

class RecommenderTrainer:
    def __init__(self, n_foods, n_user_features):
        """初始化训练器"""
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model = FoodRecommenderModel(n_foods, n_user_features).to(self.device)
        self.optimizer = torch.optim.Adam(self.model.parameters())
        self.criterion = nn.BCELoss()
        
    def train_step(self, food_idx, user_features, labels):
        """
        训练一个批次
        Args:
            food_idx: 食物ID batch
            user_features: 用户特征 batch
            labels: 标签 batch
        Returns:
            loss: 损失值
        """
        self.model.train()
        self.optimizer.zero_grad()
        
        # 移动数据到设备
        food_idx = food_idx.to(self.device)
        user_features = user_features.to(self.device)
        labels = labels.to(self.device)
        
        # 前向传播
        predictions = self.model(food_idx, user_features)
        loss = self.criterion(predictions, labels)
        
        # 反向传播
        loss.backward()
        self.optimizer.step()
        
        return loss.item()
    
    def predict(self, food_idx, user_features):
        """
        预测推荐分数
        Args:
            food_idx: 食物ID
            user_features: 用户特征
        Returns:
            推荐分数
        """
        self.model.eval()
        with torch.no_grad():
            food_idx = food_idx.to(self.device)
            user_features = user_features.to(self.device)
            predictions = self.model(food_idx, user_features)
        return predictions.cpu().numpy()

def create_user_features(preferences):
    """
    将用户偏好转换为特征向量
    Args:
        preferences: 用户偏好字典
    Returns:
        特征向量
    """
    # 示例特征编码
    feature_vector = []
    
    # 编码目标
    goals = {'减重': [1, 0], '增肌': [0, 1], '保持': [0, 0]}
    feature_vector.extend(goals.get(preferences.get('goal', '保持'), [0, 0]))
    
    # 编码消化系统状况
    digestion = {'正常': [1, 0], '敏感': [0, 1]}
    feature_vector.extend(digestion.get(preferences.get('digestion', '正常'), [1, 0]))
    
    # 编码预算水平
    budget = {'经济': [1, 0, 0], '中等': [0, 1, 0], '高端': [0, 0, 1]}
    feature_vector.extend(budget.get(preferences.get('budget', '中等'), [0, 1, 0]))
    
    # 编码活动水平
    activity = {'低': [1, 0, 0], '中等': [0, 1, 0], '高': [0, 0, 1]}
    feature_vector.extend(activity.get(preferences.get('activity_level', '中等'), [0, 1, 0]))
    
    return torch.FloatTensor(feature_vector)

def create_food_features(food_data):
    """
    创建食物特征矩阵
    Args:
        food_data: 食物数据DataFrame
    Returns:
        特征矩阵
    """
    # 提取相关营养特征
    features = [
        '能量(千卡)', '蛋白质(克)', '脂肪(克)', 
        '碳水化合物(克)', '膳食纤维(克)', '钙(mg)',
        '铁(mg)', '维生素A(μg)', '维生素C(mg)'
    ]
    
    # 创建特征矩阵
    feature_matrix = food_data[features].fillna(0).values
    
    # 标准化特征
    feature_matrix = (feature_matrix - np.mean(feature_matrix, axis=0)) / np.std(feature_matrix, axis=0)
    
    return torch.FloatTensor(feature_matrix)