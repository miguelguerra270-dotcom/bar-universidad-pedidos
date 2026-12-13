from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional
import uuid


class OrderStatus(str, Enum):
    PENDING = "PENDING"
    PREPARING = "PREPARING"
    READY = "READY"
    DELIVERED = "DELIVERED"


@dataclass(frozen=True)
class MenuItem:
    id: str
    name: str
    price: float

    def __post_init__(self) -> None:
        if self.price < 0:
            raise ValueError("El precio del producto no puede ser negativo.")


@dataclass
class OrderItem:
    item: MenuItem
    quantity: int

    def subtotal(self) -> float:
        return round(self.item.price * self.quantity, 2)


class OrderObserver(ABC):
    @abstractmethod
    def update(self, order: "Order") -> None:
        pass


class ConsoleNotificationObserver(OrderObserver):
    def __init__(self, channel: str = "PUSH") -> None:
        self.channel = channel
        self.messages: List[str] = []

    def update(self, order: "Order") -> None:
        msg = f"[{self.channel}] Pedido #{order.id} (Cliente {order.customer_id}) -> {order.status.value}"
        self.messages.append(msg)


@dataclass
class Order:
    id: str
    customer_id: str
    items: List[OrderItem]
    status: OrderStatus = OrderStatus.PENDING
    observers: List[OrderObserver] = field(default_factory=list)

    def gross_total(self) -> float:
        return round(sum(line.subtotal() for line in self.items), 2)

    def attach_observer(self, observer: OrderObserver) -> None:
        if observer not in self.observers:
            self.observers.append(observer)

    def detach_observer(self, observer: OrderObserver) -> None:
        if observer in self.observers:
            self.observers.remove(observer)

    def set_status(self, new_status: OrderStatus) -> None:
        self.status = new_status
        if self.status == OrderStatus.READY:
            self._notify_observers()

    def _notify_observers(self) -> None:
        for observer in list(self.observers):
            observer.update(self)


class IPromotionStrategy(ABC):
    @abstractmethod
    def calculate_discount(self, order: Order) -> float:
        pass


class NoPromotionStrategy(IPromotionStrategy):
    def calculate_discount(self, order: Order) -> float:
        return 0.0


class StudentComboStrategy(IPromotionStrategy):
    """Aplica 15% de descuento en pedidos desde 10.00."""

    def calculate_discount(self, order: Order) -> float:
        subtotal = order.gross_total()
        if subtotal >= 10.0:
            return round(subtotal * 0.15, 2)
        return 0.0


class HappyHourStrategy(IPromotionStrategy):
    """Aplica descuento fijo de 2.50 en pedidos desde 8.00."""

    def calculate_discount(self, order: Order) -> float:
        subtotal = order.gross_total()
        if subtotal >= 8.0:
            return 2.50
        return 0.0


class IOrderRepository(ABC):
    @abstractmethod
    def save(self, order: Order) -> None:
        pass

    @abstractmethod
    def get_by_id(self, order_id: str) -> Optional[Order]:
        pass


class InMemoryOrderRepository(IOrderRepository):
    def __init__(self) -> None:
        self._orders: Dict[str, Order] = {}

    def save(self, order: Order) -> None:
        self._orders[order.id] = order

    def get_by_id(self, order_id: str) -> Optional[Order]:
        return self._orders.get(order_id)


class OrderFactory:
    def __init__(self, default_observers: Optional[List[OrderObserver]] = None) -> None:
        self._default_observers = default_observers or []

    def create_order(self, customer_id: str, items: List[OrderItem]) -> Order:
        if not customer_id or not customer_id.strip():
            raise ValueError("El identificador del estudiante es obligatorio.")
        if not items or any(line.quantity <= 0 for line in items):
            raise ValueError("El pedido debe tener al menos un ítem con cantidad mayor a 0.")

        order = Order(
            id=str(uuid.uuid4())[:8],
            customer_id=customer_id.strip(),
            items=list(items),
            status=OrderStatus.PENDING,
        )
        for observer in self._default_observers:
            order.attach_observer(observer)
        return order


class OrderService:
    def __init__(
        self,
        factory: OrderFactory,
        repository: IOrderRepository,
        promotion_strategy: IPromotionStrategy,
    ) -> None:
        self._factory = factory
        self._repository = repository
        self._promotion_strategy = promotion_strategy

    def set_promotion_strategy(self, strategy: IPromotionStrategy) -> None:
        self._promotion_strategy = strategy

    def create_order(self, customer_id: str, items: List[OrderItem]) -> Order:
        order = self._factory.create_order(customer_id, items)
        self._repository.save(order)
        return order

    def calculate_total(self, order_id: str) -> float:
        order = self._repository.get_by_id(order_id)
        if order is None:
            raise LookupError(f"Pedido '{order_id}' no encontrado.")
        discount = self._promotion_strategy.calculate_discount(order)
        final_total = order.gross_total() - discount
        return round(max(0.0, final_total), 2)

    def mark_order_ready(self, order_id: str) -> Order:
        order = self._repository.get_by_id(order_id)
        if order is None:
            raise LookupError(f"Pedido '{order_id}' no encontrado.")
        order.set_status(OrderStatus.READY)
        self._repository.save(order)
        return order
