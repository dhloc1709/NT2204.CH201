"""
Train LSTM model for invocation prediction.

Architecture:
  LSTM(64, return_sequences=True) → Dropout(0.2)
  → LSTM(32) → Dropout(0.2)
  → Dense(16, ReLU) → Dense(1)

Input:  (batch, 12 timesteps, 26 features)
Output: (batch, 1) — predicted invocation count 5 phút tới
"""
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, TensorDataset
import numpy as np
import json
import matplotlib.pyplot as plt
from common import DIR_FEATURES, DIR_MODELS, FILE_LSTM_BEST, FILE_LSTM_FULL

# Config
BATCH_SIZE = 32
EPOCHS = 100
LR = 1e-3
WEIGHT_DECAY = 1e-5
PATIENCE = 15
DEVICE = torch.device("cpu")


class LSTMPredictor(nn.Module):
    def __init__(self, input_dim: int, hidden1=64, hidden2=32, fc_dim=16,
                 dropout=0.2):
        super().__init__()
        self.lstm1 = nn.LSTM(input_dim, hidden1, batch_first=True)
        self.dropout1 = nn.Dropout(dropout)
        self.lstm2 = nn.LSTM(hidden1, hidden2, batch_first=True)
        self.dropout2 = nn.Dropout(dropout)
        self.fc1 = nn.Linear(hidden2, fc_dim)
        self.relu = nn.ReLU()
        self.fc2 = nn.Linear(fc_dim, 1)

    def forward(self, x):
        x, _ = self.lstm1(x)
        x = self.dropout1(x)
        x, _ = self.lstm2(x)
        x = self.dropout2(x[:, -1, :])  # last timestep only
        x = self.fc1(x)
        x = self.relu(x)
        x = self.fc2(x)
        return x.squeeze(-1)


def load_data(filename: str):
    """Load PyTorch tensor dataset"""
    data = torch.load(DIR_FEATURES / filename)
    return data["X"].to(DEVICE), data["y"].to(DEVICE), data["feature_names"]


def train_epoch(model, loader, optimizer, criterion):
    model.train()
    total_loss = 0
    for X_batch, y_batch in loader:
        optimizer.zero_grad()
        pred = model(X_batch)
        loss = criterion(pred, y_batch)
        loss.backward()
        optimizer.step()
        total_loss += loss.item()
    return total_loss / len(loader)


def evaluate(model, loader, criterion):
    model.eval()
    total_loss, mae_sum = 0, 0
    with torch.no_grad():
        for X_batch, y_batch in loader:
            pred = model(X_batch)
            loss = criterion(pred, y_batch)
            total_loss += loss.item()
            mae_sum += torch.abs(pred - y_batch).sum().item()
    return total_loss / len(loader), mae_sum / len(loader.dataset)


def plot_losses(train_losses, val_losses):
    plt.figure(figsize=(8, 4))
    plt.plot(train_losses, label="Train MSE")
    plt.plot(val_losses, label="Val MSE")
    plt.xlabel("Epoch")
    plt.ylabel("MSE Loss")
    plt.legend()
    plt.title("LSTM Training Curves")
    plt.savefig(DIR_MODELS / "training_curves.png", dpi=100)
    plt.close()


if __name__ == "__main__":
    print("=" * 50)
    print("LSTM Training — Invocation Prediction")
    print("=" * 50)

    # Seed cố định để kết quả reproducible — không set seed trước đây khiến
    # Test R² dao động 0.67-0.76 giữa các lần chạy trên dataset nhỏ này.
    SEED = 42
    torch.manual_seed(SEED)
    np.random.seed(SEED)

    # Load data
    X_train, y_train, feature_names = load_data("train.pt")
    X_val, y_val, _ = load_data("val.pt")
    X_test, y_test, _ = load_data("test.pt")
    input_dim = X_train.shape[-1]
    print(f"Input dim: {input_dim} features, Window: {X_train.shape[1]}")
    print(f"Train: {X_train.shape[0]} | Val: {X_val.shape[0]} | Test: {X_test.shape[0]}")

    # DataLoaders
    train_loader = DataLoader(TensorDataset(X_train, y_train),
                              batch_size=BATCH_SIZE, shuffle=True)
    val_loader = DataLoader(TensorDataset(X_val, y_val),
                            batch_size=BATCH_SIZE)
    test_loader = DataLoader(TensorDataset(X_test, y_test),
                             batch_size=BATCH_SIZE)

    # Model
    model = LSTMPredictor(input_dim).to(DEVICE)
    print(f"Model params: {sum(p.numel() for p in model.parameters()):,}")

    criterion = nn.MSELoss()
    optimizer = optim.Adam(model.parameters(), lr=LR, weight_decay=WEIGHT_DECAY)
    scheduler = optim.lr_scheduler.ReduceLROnPlateau(optimizer, patience=5, factor=0.5)

    # Training loop with early stopping
    train_losses, val_losses = [], []
    best_val_loss = float("inf")
    best_epoch = 0

    for epoch in range(1, EPOCHS + 1):
        train_loss = train_epoch(model, train_loader, optimizer, criterion)
        val_loss, val_mae = evaluate(model, val_loader, criterion)
        scheduler.step(val_loss)

        train_losses.append(train_loss)
        val_losses.append(val_loss)

        if val_loss < best_val_loss:
            best_val_loss = val_loss
            best_epoch = epoch
            torch.save({
                "model_state_dict": model.state_dict(),
                "input_dim": input_dim,
                "feature_names": feature_names,
                "val_loss": best_val_loss,
                "val_mae": val_mae,
            }, DIR_MODELS / "lstm_best.pt")
            improved = "*"
        else:
            improved = ""

        if epoch % 10 == 0:
            print(f"Epoch {epoch:3d}/{EPOCHS} | "
                  f"Train MSE: {train_loss:.6f} | "
                  f"Val MSE: {val_loss:.6f} | Val MAE: {val_mae:.6f} {improved}")

        # Early stopping
        if epoch - best_epoch >= PATIENCE:
            print(f"\nEarly stopping at epoch {epoch} (best: {best_epoch})")
            break

    # Test evaluation
    checkpoint = torch.load(DIR_MODELS / "lstm_best.pt")
    model.load_state_dict(checkpoint["model_state_dict"])
    test_loss, test_mae = evaluate(model, test_loader, criterion)
    print(f"\n=== Final Results ===")
    print(f"Best epoch: {best_epoch}")
    print(f"Test MSE: {test_loss:.6f}")
    print(f"Test MAE: {test_mae:.6f}")
    print(f"Test RMSE: {np.sqrt(test_loss):.6f}")

    # R² score
    model.eval()
    all_preds, all_actuals = [], []
    with torch.no_grad():
        for X_batch, y_batch in test_loader:
            pred = model(X_batch)
            all_preds.append(pred.numpy())
            all_actuals.append(y_batch.numpy())
    preds = np.concatenate(all_preds)
    actuals = np.concatenate(all_actuals)
    ss_res = np.sum((actuals - preds) ** 2)
    ss_tot = np.sum((actuals - actuals.mean()) ** 2)
    r2 = 1 - ss_res / ss_tot
    print(f"Test R²: {r2:.6f}")

    # Save final model
    torch.save(model, DIR_MODELS / "lstm_full.pt")
    plot_losses(train_losses, val_losses)
    print(f"\nModel saved to {DIR_MODELS}/")
    print(f"Training curves: {DIR_MODELS}/training_curves.png")
