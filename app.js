/*
  ЛОГИКА ИНТЕРФЕЙСА

  Здесь находятся переключение разделов, отрисовка карточек,
  добавление демонстрационных записей и эхо-консоль.
  Никаких сетевых запросов, SSH-команд или операций с файлами здесь нет.
*/

(function () {
  "use strict";

  var addedDevices = [];
  var nextId = 1;

  function byId(id) {
    return document.getElementById(id);
  }

  // Защищаем текст, который пользователь вводит в форму.
  function safeText(value) {
    return String(value).replace(/[&<>"']/g, function (character) {
      var replacements = {
        "&": "&amp;", "<": "&lt;", ">": "&gt;",
        '"': "&quot;", "'": "&#39;"
      };
      return replacements[character];
    });
  }

  function allDevices() {
    return SAMPLE_DEVICES.map(function (device, index) {
      var copy = {};
      for (var key in device) {
        if (Object.prototype.hasOwnProperty.call(device, key)) copy[key] = device[key];
      }
      copy.id = "sample-" + index;
      return copy;
    }).concat(addedDevices);
  }

  function makeCard(device) {
    var statusText = device.status === "online" ? "Демо: доступен" : "Демо: нет данных";
    var statusClass = device.status === "online" ? "status online" : "status offline";
    return '<article class="device-card">' +
      '<div class="device-top"><div class="device-icon">▣</div><div><h3>' +
      safeText(device.name) + '</h3><span class="ip">' + safeText(device.ip) +
      ' : ' + safeText(device.port) + '</span></div></div>' +
      '<p class="device-description">' + safeText(device.description || "Без описания") + '</p>' +
      '<div class="device-bottom"><span class="' + statusClass + '">' + statusText +
      '</span><button class="button small" data-connect="' + safeText(device.name) +
      '">Подключиться</button></div></article>';
  }

  function renderDevices() {
    var list = allDevices();
    var fixed = list.filter(function (device) { return device.type === "fixed"; });
    var dynamic = list.filter(function (device) { return device.type === "dynamic"; });

    byId("fixedDevices").innerHTML = fixed.map(makeCard).join("") || "<p>Список пуст.</p>";
    byId("dynamicDevices").innerHTML = dynamic.map(makeCard).join("") || "<p>Список пуст.</p>";
    byId("totalCount").textContent = list.length;
    byId("fixedCount").textContent = fixed.length;
    byId("dynamicCount").textContent = dynamic.length;
  }

  function showView(viewName) {
    var views = document.querySelectorAll(".view");
    var buttons = document.querySelectorAll(".nav");
    var names = {
      devices: "Устройства",
      files: "Файлы (пример)",
      terminal: "Консоль (демо)",
      settings: "Настройки стенда"
    };
    var i;

    for (i = 0; i < views.length; i++) {
      views[i].classList.toggle("active", views[i].id === viewName);
    }
    for (i = 0; i < buttons.length; i++) {
      buttons[i].classList.toggle("active", buttons[i].getAttribute("data-view") === viewName);
    }
    byId("breadcrumb").textContent = names[viewName] || viewName;
  }

  // Левое меню.
  var navButtons = document.querySelectorAll(".nav");
  for (var n = 0; n < navButtons.length; n++) {
    navButtons[n].addEventListener("click", function () {
      showView(this.getAttribute("data-view"));
    });
  }

  // Кнопка "Добавить запись" на главной странице.
  var openButtons = document.querySelectorAll("[data-open]");
  for (var o = 0; o < openButtons.length; o++) {
    openButtons[o].addEventListener("click", function () {
      showView(this.getAttribute("data-open"));
    });
  }

  // Кнопка подключения — только демонстрационное уведомление.
  document.addEventListener("click", function (event) {
    var target = event.target;
    if (target && target.getAttribute("data-connect")) {
      alert("Демо-режим: для «" + target.getAttribute("data-connect") +
        "» сетевое подключение не выполняется.");
    }
  });

  // Добавляем новую запись только в память открытой страницы.
  byId("addForm").addEventListener("submit", function (event) {
    event.preventDefault();

    var name = byId("deviceName").value.replace(/^\s+|\s+$/g, "");
    var ip = byId("deviceIp").value.replace(/^\s+|\s+$/g, "");
    var port = parseInt(byId("devicePort").value, 10);

    if (!name || !ip || !port || port < 1 || port > 65535) {
      alert("Проверь название, IP-адрес и порт.");
      return;
    }

    addedDevices.push({
      id: nextId++,
      name: name,
      ip: ip,
      port: port,
      type: byId("deviceType").value,
      description: "Добавлено вручную в текущей сессии",
      status: "unknown"
    });

    this.reset();
    byId("devicePort").value = "22";
    renderDevices();
    alert("Запись добавлена. После обновления страницы она исчезнет.");
  });

  // Эхо-консоль: отображает введённую строку, но не исполняет её.
  byId("terminalForm").addEventListener("submit", function (event) {
    event.preventDefault();
    var input = byId("terminalInput");
    var value = input.value.replace(/^\s+|\s+$/g, "");
    if (!value) return;

    var line = document.createElement("p");
    line.textContent = "demo@local:~$ " + value + "  [текст не выполнен]";
    byId("terminalOutput").appendChild(line);
    input.value = "";
    byId("terminalOutput").scrollTop = byId("terminalOutput").scrollHeight;
  });

  // Показываем значения из config.js в разделе настроек.
  byId("testName").textContent = TEST_DEVICE.name;
  byId("testIp").textContent = TEST_DEVICE.ip;
  byId("testPort").textContent = TEST_DEVICE.port;
  byId("today").textContent = new Date().toLocaleDateString("ru-RU");

  renderDevices();
}());