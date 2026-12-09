/*
  НАСТРОЙКИ ДЛЯ НАЧИНАЮЩЕГО

  Меняй значения ниже и сохраняй файл.
  IP и порт пока нужны только для отображения в интерфейсе.
  Программа НЕ подключается к устройствам и НЕ проверяет порты.
*/

const TEST_DEVICE = {
  name: "Мой тестовый стенд",
  ip: "10.0.0.15", // Замени на IP своего тестового стенда
  port: 22          // SSH обычно использует порт 22; здесь это просто подпись
};

// Демонстрационные записи, которые изначально видны в списке.
const SAMPLE_DEVICES = [
  { name: "PSI Station 01", ip: "10.10.1.21", port: 5792, type: "fixed", description: "Северный участок", status: "online" },
  { name: "PSI Station 02", ip: "10.10.1.22", port: 5792, type: "fixed", description: "Центральный участок", status: "online" },
  { name: "PSI Station 03", ip: "10.10.1.23", port: 5792, type: "fixed", description: "Южный участок", status: "offline" },
  { name: "Mobile Node 04", ip: "10.10.2.104", port: 1022, type: "dynamic", description: "Демо-запись", status: "online" },
  { name: "Mobile Node 05", ip: "10.10.2.105", port: 2022, type: "dynamic", description: "Демо-запись", status: "online" },
  { name: "Mobile Node 06", ip: "10.10.2.106", port: 1022, type: "dynamic", description: "Демо-запись", status: "offline" }
];