import pytest

from src.order_module import (
    ConsoleNotificationObserver,
    HappyHourStrategy,
    InMemoryOrderRepository,
    MenuItem,
    NoPromotionStrategy,
    OrderFactory,
    OrderItem,
    OrderService,
    OrderStatus,
    StudentComboStrategy,
)


@pytest.fixture
def sample_order_items():
    sandwich = MenuItem(id="M1", name="Sándwich de pollo", price=4.50)
    juice = MenuItem(id="M2", name="Jugo natural", price=2.00)
    return [OrderItem(item=sandwich, quantity=2), OrderItem(item=juice, quantity=1)]


def test_1_create_order_initializes_pending_and_persists(sample_order_items):
    repo = InMemoryOrderRepository()
    service = OrderService(OrderFactory(), repo, NoPromotionStrategy())

    order = service.create_order("STU-001", sample_order_items)

    assert len(order.id) == 8
    assert order.status == OrderStatus.PENDING
    assert repo.get_by_id(order.id) is order


def test_2_create_order_empty_items_raises_value_error():
    service = OrderService(OrderFactory(), InMemoryOrderRepository(), NoPromotionStrategy())

    with pytest.raises(ValueError):
        service.create_order("STU-001", [])


def test_3_create_order_zero_or_negative_quantity_raises_value_error():
    service = OrderService(OrderFactory(), InMemoryOrderRepository(), NoPromotionStrategy())
    invalid_items = [OrderItem(item=MenuItem(id="M1", name="Café", price=1.50), quantity=0)]

    with pytest.raises(ValueError):
        service.create_order("STU-001", invalid_items)


def test_4_calculate_total_no_promotion(sample_order_items):
    service = OrderService(OrderFactory(), InMemoryOrderRepository(), NoPromotionStrategy())
    order = service.create_order("STU-002", sample_order_items)

    assert service.calculate_total(order.id) == 11.00


def test_5_calculate_total_student_combo_promotion(sample_order_items):
    service = OrderService(OrderFactory(), InMemoryOrderRepository(), StudentComboStrategy())
    order = service.create_order("STU-003", sample_order_items)

    assert service.calculate_total(order.id) == 9.35


def test_6_calculate_total_happy_hour_promotion(sample_order_items):
    service = OrderService(OrderFactory(), InMemoryOrderRepository(), HappyHourStrategy())
    order = service.create_order("STU-004", sample_order_items)

    assert service.calculate_total(order.id) == 8.50


def test_7_mark_order_ready_notifies_observers(sample_order_items):
    notifier = ConsoleNotificationObserver(channel="PUSH")
    factory = OrderFactory(default_observers=[notifier])
    service = OrderService(factory, InMemoryOrderRepository(), NoPromotionStrategy())
    order = service.create_order("STU-005", sample_order_items)

    updated = service.mark_order_ready(order.id)

    assert updated.status == OrderStatus.READY
    assert len(notifier.messages) == 1
    assert f"Pedido #{order.id}" in notifier.messages[0]
    assert "READY" in notifier.messages[0]


def test_8_calculate_total_nonexistent_order_raises_lookup_error():
    service = OrderService(OrderFactory(), InMemoryOrderRepository(), NoPromotionStrategy())

    with pytest.raises(LookupError):
        service.calculate_total("INVALID-ID")
