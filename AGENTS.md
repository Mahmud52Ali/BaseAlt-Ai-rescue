# Repository Guidelines

## Структура проекта

ALT AI Rescue добавляет режим восстановления в ALT Workstation.

- `src/live/` содержит init, меню, запуск агента и работу с установленной ОС.
  Меню вызывает `launcher.launch_agent()`, команды ремонта идут через chroot.
- `src/collector/` выбирает обычную загрузку и анализирует её журнал.
- `src/ai_agent/agent.py` управляет диагностикой, планированием и ремонтом.
  В `tools/` находятся инструменты, их схемы и проверка команд.
- `src/model/` содержит клиент API, настройки, сервер llama.cpp и установщик
  весов. Сервер работает в среде восстановления только в локальном режиме.
- `src/firmware/` создаёт справочник сетевых драйверов ядра Rescue при сборке.
  При установке и обновлении core команда `alt-ai-rescue-update` выбирает
  прошивки из `/lib/firmware` по устройствам в `/sys` и при необходимости
  создаёт `/boot/alt-ai-rescue/firmware.img`.
- `grub/` содержит загрузочную запись, `packaging/alt-ai-rescue.spec` описывает RPM.
  Начиная с alt10 Python-код поставляется внутри initramfs.

## Сборка и локальные проверки

Выполняйте команды из корня репозитория.

- Для сборки используйте `packaging/build-rpm-p11.sh`. С версии alt13
  `packaging/build-live.sh` готовит `vmlinuz`, `initrd.img` и `firmware.json`
  для rpmbuild в отдельном контейнере ALT p11.
- `python3 -m compileall -q src` проверяет синтаксис Python.
- `python3 packaging/test-firmware.py` проверяет подбор прошивок и замену
  архива на Linux с GNU cpio.
- Проверьте синтаксис каждого скрипта POSIX shell.

  ```sh
  sh -n src/model/install-model &&
      sh -n grub/42_alt_ai_rescue &&
      sh -n src/live/network/start.sh &&
      sh -n src/live/init
  for f in packaging/*.sh; do
      bash -n "$f" || exit 1
  done
  ```

## Стиль кода и именование

Используйте отступ в четыре пробела в коде Python и POSIX shell. Имена модулей
и функций Python пишите в `snake_case`, констант — в `UPPER_CASE`. Следуйте
принятому именованию скриптов и юнитов с префиксом `alt-ai-rescue`. Сохраняйте
окончания строк LF для файлов Linux согласно `.gitattributes`.

Сохраняй удобочитаемость и простоту кода.

## Тестирование

В проекте приняты синтаксические и ручные проверки. Git игнорирует локальные
каталоги `tests/` и `windows-test/`.

Для ручной проверки установите нужный RPM в виртуальной машине с ALT Workstation
командой `apt-get install <путь-к-rpm>`, обновите меню GRUB и загрузитесь в
**ALT AI Rescue**. Выберите ОС и убедитесь, что пункт `Scan journal and disks`
создаёт `/run/alt-ai-rescue/findings-latest.json`. При изменении работы с моделью проверьте затронутые
режимы (API или llama.cpp). Для изменений RPM проверьте затронутые сценарии
установки, обновления или удаления.

## Коммиты и пул-реквесты

Выбирайте короткие заголовки коммитов, которые описывают действие, например
`Add installation instructions to README.md`. В пул-реквесте опишите изменение
и результаты проверок, укажите связанные задачи. Для изменений консоли добавьте
снимок экрана или фрагмент вывода. Храните ключ API модели в
`/etc/alt-ai-rescue/model.conf` с правами `0600` и удаляйте его из публикуемых
примеров и диагностических материалов.

## Сборка и выдача RPM для ALT p11

Основная Ubuntu WSL и Docker находятся в `E:\WSL\Ubuntu`. Перед сборкой
проверьте свободное место через `Get-PSDrive C,E`. Рабочие файлы держите
на E:. Не запускайте локальную модель для тестов без прямой просьбы.

Для одновременной сборки RPM и гибридного ISO выполните
`wsl -d Ubuntu -- env BUILD_ISO=1 bash packaging/build-rpm-p11.sh`.
Укажите пользователю также путь к ISO. Для проверки BIOS запустите
`wsl -d Ubuntu -- python3 packaging/test-live.py <путь-к-iso>`, для UEFI
добавьте `--uefi`. Сценарий использует KVM, временный диск и имитацию API.
Запускайте проверки по очереди. Наличие и качество реальной модели
этот тест не проверяет.

Если пользователь просит собрать RPM, запустите сборку из корня репозитория.
В PowerShell используйте WSL 2 с Ubuntu и работающим Docker.

```powershell
wsl -d Ubuntu -- bash packaging/build-rpm-p11.sh
```

В Bash выполните `bash packaging/build-rpm-p11.sh`. Скрипт собирает текущие
версии отслеживаемых исходников в образе на основе `alt:p11`, приводит временную
копию к LF и проверяет каждый пакет через `rpm -K`.

После успешной сборки скрипт выводит каталог `packets/<версия>-<релиз>.<суффикс>/`.
Передайте пользователю ссылки на три RPM из этого каталога (`alt-ai-rescue-core`,
`alt-ai-rescue-local` и `alt-ai-rescue`) и журнал `build.log`.

Для проверки зависимостей полной установки подключите этот каталог в отдельный
контейнер `alt:p11` как `/artifacts`. После `apt-get update` выполните
`apt-get -s install /artifacts/*.noarch.rpm`. Пакет `llama.cpp-cpu` добавляется
в initramfs при сборке, установка сервера в основную ОС не требуется.

## Тестовая ALT Workstation в VirtualBox на Windows

На этом компьютере ВМ называется `basealt`, пользователь — `barsik`.
Проверены экран, клавиатура, `su -`, обмен файлами и SSH по ключу
для `barsik` и `root` (команда `id`). Тестовый ключ и проброс удалены.
На alt13 проверена загрузка через GRUB с `firmware.img` и без него.
Штатной карте ВМ `e1000` прошивки не нужны. Для проверки архива использовали
тестовый идентификатор Realtek и файлы из ALT.

### Консоль и файлы

В PowerShell 7 из корня проекта проверьте состояние ВМ и текущие правила NAT.

```powershell
$vb = 'D:\progumming\virt_box\VBoxManage.exe'
$vm = 'basealt'
$share = 'E:\VM\VM_share'
$screen = Join-Path $env:TEMP "basealt-$([guid]::NewGuid()).png"
& $vb list runningvms
& $vb showvminfo $vm | Select-String 'State:|Rule\(|VM_share|NIC 1:'
& $vb controlvm $vm screenshotpng $screen
```

Откройте PNG через `view_image`. На рабочем столе ALT терминал открывается
через Ctrl+Alt+T. Перед отправкой текста проверьте фокус и раскладку по
свежему снимку. Пример для уже открытой оболочки:

```powershell
& $vb controlvm $vm keyboardputstring 'id'
& $vb controlvm $vm keyboardputscancode 1c 9c
& $vb controlvm $vm screenshotpng $screen
```

Ctrl+Alt+T — `keyboardputscancode 1d 38 14 94 b8 9d`, Enter — `1c 9c`.
Для root выполните `su -`. Если пароль недоступен, попросите пользователя
ввести его в консоли. Не сохраняйте пароли в репозитории или командах.
Вход root через VBoxManage Guest Control при проверке не сработал.

Общая папка `E:\VM\VM_share` доступна в ALT как `/media/sf_VM_share`
в обе стороны. Проверьте `findmnt -t vboxsf`. Для передачи RPM создайте
отдельный подкаталог сборки через `New-Item -ItemType Directory`, скопируйте
туда нужные пакеты через `Copy-Item`. В ALT проверьте `rpm -K` и установите
только нужные RPM по абсолютным путям. Логи забирайте через тот же каталог.
Передача файлов через буфер и Drag and Drop отключены.

### Временный SSH для автоматических проверок

В обычной загрузке работает `sshd`, сетевой адаптер 1 — NAT. Если есть
готовый доступ, используйте его. Иначе для временного подключения проверьте,
что порт 22252 и имя правила свободны. Пробрасывайте только на localhost.

```powershell
$key = Join-Path $env:TEMP "basealt-$([guid]::NewGuid())"
ssh-keygen.exe -q -t ed25519 -N '' -f $key -C basealt-test
ssh-keygen.exe -lf "$key.pub"
[IO.File]::Copy("$key.pub", "$share\basealt-test.pub", $false)
& $vb controlvm $vm natpf1 'basealt-test,tcp,127.0.0.1,22252,,22'
```

Используйте свободные имена временных файлов. Закрытый ключ остаётся
на Windows. В консоли ALT под root проверьте отпечаток ключа клиента
по выводу Windows и запомните отпечаток сервера:

```sh
pub=/media/sf_VM_share/basealt-test.pub
ssh-keygen -lf "$pub"
ssh-keygen -lf /etc/openssh/ssh_host_ed25519_key.pub
```

Для обычных задач выберите `barsik`, для установки RPM при необходимости
замените его на `root`. Создайте отдельный файл только если путь свободен.
Если файл уже есть, не перезаписывайте его, используйте консоль.

```sh
auth=/etc/openssh/authorized_keys/barsik
(set -C; umask 022; sed 's/^/restrict /' "$pub" > "$auth") && ssh-keygen -lf "$auth"
```

Сверьте отпечаток созданного файла. На Windows выберите того же пользователя.
При первом подключении подтвердите ключ сервера только после сверки с ALT.

```powershell
$login = 'barsik'
$opts = @('-i', $key, '-p', '22252', '-o', 'IdentitiesOnly=yes',
          '-o', "UserKnownHostsFile=$key.host", '-o', 'HostKeyAlgorithms=ssh-ed25519')
ssh.exe @opts "$login@127.0.0.1" id
```

После теста в той же консоли ALT удалите только созданный вами файл,
если он не изменился. Выйдите из root.

```sh
sed 's/^/restrict /' "$pub" | cmp -s - "$auth" && unlink "$auth"
exit
```

В PowerShell уберите своё правило и временные файлы. При частичном сбое
убирайте только те объекты, которые удалось создать в этом запуске.

```powershell
& $vb controlvm $vm natpf1 delete basealt-test
Remove-Item -LiteralPath $key,"$key.pub","$key.host","$share\basealt-test.pub",$screen
```

### Загрузка Rescue

С alt8 GRUB запускает независимую среду из `/boot/alt-ai-rescue/`.
Код меню и работы с дисками находится в `src/live/`. Выбор 1 ищет ОС
и монтирует её в `/target` для чтения, 2 собирает отчёт, 3 запускает
агента, 4 открывает оболочку в RAM, 5 открывает chroot с записью.
Перед перезагрузкой сохраните результаты и завершите временный SSH.
В GRUB и Rescue SSH и общая папка могут быть недоступны. Используйте
`screenshotpng` и `keyboardputscancode` по текущему экрану. Не полагайтесь
на номер пункта меню. Проверьте `findings-latest.json` в
`/var/log/alt-ai-rescue/` или `/run/alt-ai-rescue/`. Данные из `/run`
сохраните до перезагрузки. Откат снимка ВМ удаляет последующие изменения,
поэтому не выполняйте его без согласования.
