<script>
import { reactive } from 'vue'

const sectionPath = '/:resource(pets|categories|breeds|orders)'
const itemPath = sectionPath + '/:id([1-9][0-9]*)'
export const routes = [
  { path: '/', redirect: '/pets' },
  { path: '/login', name: 'login' },
  { path: '/register', name: 'register' },
  { path: sectionPath, name: 'list' },
  { path: sectionPath + '/new', name: 'create' },
  { path: itemPath, name: 'detail' },
  { path: itemPath + '/edit', name: 'edit' },
  { path: '/:pathMatch(.*)*', redirect: '/pets' },
]

const storageKey = 'petshop.session'
let session = JSON.parse(sessionStorage.getItem(storageKey) || 'null')
let refreshRequest
const account = reactive({ name: '', staff: false, notice: '' })

function saveSession() {
  sessionStorage.setItem(storageKey, JSON.stringify(session))
}

function logoutSession() {
  session = null
  refreshRequest = null
  sessionStorage.removeItem(storageKey)
  Object.assign(account, { name: '', staff: false, notice: '' })
}

async function send(path, { method = 'GET', body, token, signal } = {}) {
  const headers = { Accept: 'application/json' }
  if (token) headers.Authorization = `Bearer ${token}`
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  const response = await fetch(path, { method, headers, body: JSON.stringify(body), signal })
  if (response.status === 204) return

  const data = await response.json().catch(() => null)
  if (response.ok && data !== null) return data
  const message = data?.detail || (response.status >= 500 ? 'API временно недоступен.' : `Ошибка API (${response.status}).`)
  throw Object.assign(new Error(message), { status: response.status, data })
}

async function request(path, options = {}) {
  const current = session
  const token = current?.access
  try {
    return await send(path, { ...options, token })
  } catch (error) {
    if (error.status !== 401 || !current?.refresh || session !== current) throw error
  }

  if (current.access === token) {
    if (!refreshRequest) {
      const pending = send('/api/token/refresh/', { method: 'POST', body: { refresh: current.refresh } })
        .then((pair) => {
          if (session === current) {
            Object.assign(current, pair)
            saveSession()
          }
        })
        .catch((error) => {
          if (session === current && [400, 401, 403].includes(error.status)) logoutSession()
          throw error
        })
        .finally(() => {
          if (refreshRequest === pending) refreshRequest = null
        })
      refreshRequest = pending
    }
    await refreshRequest
  }

  if (session !== current) throw new Error('Сеанс завершён.')
  return send(path, { ...options, token: current.access }).catch((error) => {
    if (error.status === 401 && session === current) logoutSession()
    throw error
  })
}

async function readAccess() {
  const current = session
  // Django включает actions.POST только для пользователя с правом записи.
  const info = await request('/api/v1/categories/', { method: 'OPTIONS' })
  if (session === current) {
    account.name = current.username
    account.staff = Boolean(info.actions?.POST)
  }
}

function needsLogin(route) {
  return route.params.resource === 'orders' || ['create', 'edit'].includes(route.name)
}

export async function checkAccess(to) {
  if (session && !account.name) {
    try {
      await readAccess()
    } catch (error) {
      if (error.status === 401 && session) logoutSession()
    }
  }
  if (needsLogin(to) && !account.name) {
    return { name: 'login', query: { next: to.fullPath }, replace: true }
  }
  if (account.name && ['login', 'register'].includes(to.name)) return '/pets'
  const { resource, id } = to.params
  if (['create', 'edit'].includes(to.name) && resource !== 'orders' && !account.staff) {
    return id ? `/${resource}/${id}` : `/${resource}`
  }
}
</script>

<script setup>
import { onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

const auth = account
const route = useRoute()
const router = useRouter()
const mode = route.name
const registering = mode === 'register'
const accountPage = mode === 'login' || registering
const resource = route.params.resource
const id = route.params.id
const listPath = `/${resource}`
const detailPath = `${listPath}/${id}`
const apiPath = (name, id) => `/api/v1/${name}/${id ? id + '/' : ''}`
const page = Math.max(1, Number.parseInt(route.query.page, 10) || 1)
const today = new Date().toISOString().slice(0, 10)
const controller = new AbortController()

// Настройки общей таблицы, карточки и формы.
const name = { key: 'name', label: 'Название', required: true, max: 100 }
const description = { key: 'description', label: 'Описание', type: 'textarea' }
const sexes = { female: 'Самка', male: 'Самец', unknown: 'Не указан' }
const sections = {
  pets: {
    title: 'Питомцы', add: 'Добавить питомца',
    columns: ['name', 'breed', 'price', 'available'],
    fields: [
      { ...name, label: 'Кличка' },
      { key: 'breed', label: 'Порода', related: 'breeds', required: true },
      { key: 'sex', label: 'Пол', choices: sexes, initial: 'unknown' },
      { key: 'birth_date', label: 'Дата рождения', type: 'date' },
      { key: 'price', label: 'Цена, ₽', type: 'price', required: true },
      description,
    ],
    extra: { available: 'Доступность' },
  },
  categories: {
    title: 'Категории', add: 'Добавить категорию',
    columns: ['name', 'description'], fields: [name, description],
  },
  breeds: {
    title: 'Породы', add: 'Добавить породу', columns: ['name', 'category'],
    fields: [name, { key: 'category', label: 'Категория', related: 'categories', required: true }],
  },
  orders: {
    title: 'Заказы', add: 'Оформить заказ', columns: ['id', 'pet', 'price', 'created_at'],
    fields: [
      { key: 'pet', label: 'Питомец', related: 'pets', required: true, fixed: true },
      { key: 'contact_phone', label: 'Контактный телефон', type: 'tel', required: true, max: 32 },
      { key: 'comment', label: 'Комментарий', type: 'textarea', max: 500 },
    ],
    extra: { customer: 'Покупатель', price: 'Цена, ₽', created_at: 'Дата оформления' },
  },
}
const section = sections[resource]
const detailFields = section ? [...section.fields.map((field) => field.key), ...Object.keys(section.extra ?? {})] : []

const username = ref('')
const password = ref('')
const error = ref('')
const busy = ref(false)
const loading = ref(false)
const ready = ref(false)
const result = ref(null)
const record = ref(null)
const values = ref({})
const options = ref({})
const names = ref({})

function errorText(failure, fieldLabel) {
  if (failure.status !== 400 || !failure.data || failure.data.detail) return failure.message
  return Object.entries(failure.data).map(([field, messages]) =>
    `${fieldLabel(field)}: ${Array.isArray(messages) ? messages.join(' ') : messages}`,
  ).join('\n')
}

async function submitAccount() {
  if (busy.value) return
  error.value = ''
  if (!username.value.trim()) {
    error.value = 'Введите имя пользователя.'
    return
  }
  busy.value = true
  try {
    const body = { username: username.value.trim(), password: password.value }
    if (registering) {
      await send('/api/register/', { method: 'POST', body })
      auth.notice = 'Аккаунт создан. Войдите с новым именем пользователя и паролем.'
      router.replace({ name: 'login', query: route.query })
      return
    }
    const tokens = await send('/api/token/', { method: 'POST', body })
    session = { ...tokens, username: body.username }
    await readAccess()
    saveSession()
    auth.notice = ''
    const next = route.query.next
    const target = typeof next === 'string' && next.startsWith('/') && !next.startsWith('//')
      ? router.resolve(next)
      : null
    router.replace(target && needsLogin(target) ? target.fullPath : '/pets')
  } catch (failure) {
    if (!registering) logoutSession()
    error.value = errorText(failure, (field) =>
      ({ username: 'Имя пользователя', password: 'Пароль' })[field] ?? 'Регистрация',
    )
  } finally {
    busy.value = false
  }
}

let leaving = false
function logout() {
  leaving = true
  logoutSession()
  router.replace('/login')
}

watch(() => auth.name, (current, previous) => {
  if (previous && !current && !leaving && needsLogin(route)) {
    router.replace({ name: 'login', query: { next: route.fullPath } })
  }
})

function label(key) {
  return section.fields.find((field) => field.key === key)?.label ?? section.extra?.[key] ?? 'Номер'
}

function show(row, key) {
  const value = row[key]
  const relation = section.fields.find((field) => field.key === key)?.related
  if (value === '' || value == null) return '—'
  if (relation) return names.value[apiPath(relation, value)] ?? '#' + value
  if (key === 'price') return Number(value).toLocaleString('ru-RU', { style: 'currency', currency: 'RUB' })
  if (key === 'available') return value ? 'Доступен' : 'Забронирован'
  if (key === 'sex') return sexes[value] || value
  if (key === 'created_at') return new Date(value).toLocaleString('ru-RU')
  return value
}

async function loadNames(rows, signal) {
  for (const field of section.fields.filter((item) => item.related)) {
    const ids = [...new Set(rows.map((row) => row[field.key]))]
    await Promise.all(ids.map(async (id) => {
      const path = apiPath(field.related, id)
      try {
        names.value[path] = (await request(path, { signal })).name
      } catch (failure) {
        if (failure.status !== 404) throw failure
      }
    }))
  }
}

async function loadOptions(resource, signal) {
  const items = []
  let current = 1
  let data
  do {
    data = await request(`${apiPath(resource)}?page_size=100&page=${current}`, { signal })
    items.push(...data.results)
    current += 1
  } while (data.next)
  return items
}

async function prepareForm(signal) {
  for (const field of section.fields) {
    const value = record.value?.[field.key] ?? field.initial ?? ''
    values.value[field.key] = value
    if (!field.related) continue
    if (mode === 'edit' && field.fixed) {
      options.value[field.key] = [await request(apiPath(field.related, value), { signal })]
    } else {
      const items = await loadOptions(field.related, signal)
      options.value[field.key] = field.key === 'pet' ? items.filter((pet) => pet.available) : items
    }
  }
  if (mode === 'create' && resource === 'orders') {
    values.value.pet = options.value.pet.find((pet) => String(pet.id) === route.query.pet)?.id ?? ''
  }
}

async function load() {
  if (accountPage) return
  const signal = controller.signal
  loading.value = true
  error.value = ''
  try {
    if (mode === 'list') {
      result.value = await request(`${apiPath(resource)}?page=${page}`, { signal })
      await loadNames(result.value.results, signal)
    } else {
      if (id) record.value = await request(apiPath(resource, id), { signal })
      if (mode === 'detail') await loadNames([record.value], signal)
      else await prepareForm(signal)
    }
    ready.value = true
  } catch (failure) {
    if (!signal.aborted) error.value = failure.message
  } finally {
    loading.value = false
  }
}

async function save() {
  const body = {}
  for (const field of section.fields) {
    if (mode === 'edit' && field.fixed) continue
    let value = values.value[field.key]
    if (typeof value === 'string') value = value.trim()
    if (field.required && value === '') {
      error.value = `Заполните поле «${field.label}».`
      return
    }
    if (field.type === 'price') value = value.replace(',', '.')
    if (field.type === 'date' && !value) value = null
    body[field.key] = value
  }
  await change(mode === 'edit' ? 'PATCH' : 'POST', body)
}

async function change(method, body) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    const saved = await request(apiPath(resource, id), { method, body })
    if (controller.signal.aborted) return
    if (method === 'DELETE') {
      auth.notice = 'Запись удалена.'
      router.push(listPath)
    } else {
      auth.notice = method === 'POST' ? 'Запись создана.' : 'Изменения сохранены.'
      router.push(`${listPath}/${saved.id}`)
    }
  } catch (failure) {
    error.value = errorText(failure, label)
  } finally {
    busy.value = false
  }
}

function remove() {
  if (!busy.value && window.confirm('Удалить эту запись?')) change('DELETE')
}

onMounted(load)
onUnmounted(() => controller.abort())
</script>

<template>
  <header>
    <strong>Зоомагазин</strong>
    <nav aria-label="Разделы">
      <RouterLink v-for="(section, key) in sections" :key="key" :to="'/' + key">{{ section.title }}</RouterLink>
    </nav>
    <template v-if="auth.name">
      <span>{{ auth.name }} · {{ auth.staff ? 'Сотрудник' : 'Покупатель' }}</span>
      <button type="button" @click="logout">Выйти</button>
    </template>
    <span v-else-if="accountPage">Гость</span>
    <template v-else>
      <RouterLink to="/login">Войти</RouterLink>
      <RouterLink to="/register">Зарегистрироваться</RouterLink>
    </template>
  </header>

  <main>
    <p v-if="auth.notice" class="notice" role="status">
      {{ auth.notice }}
      <button type="button" aria-label="Закрыть уведомление" @click="auth.notice = ''">×</button>
    </p>
    <p v-if="error" class="error" role="alert">{{ error }}</p>

    <template v-if="accountPage">
      <h1>{{ registering ? 'Регистрация покупателя' : 'Вход в систему' }}</h1>
      <form @submit.prevent="submitAccount">
        <fieldset :disabled="busy">
          <label>Имя пользователя <input v-model="username" autocomplete="username" maxlength="150" required></label>
          <label>Пароль <input v-model="password" type="password"
            :autocomplete="registering ? 'new-password' : 'current-password'" required></label>
          <button>{{ busy ? 'Подождите…' : registering ? 'Зарегистрироваться' : 'Войти' }}</button>
        </fieldset>
      </form>
      <p v-if="registering">
        Уже есть аккаунт? <RouterLink :to="{ name: 'login', query: route.query }">Войти</RouterLink>
      </p>
      <p v-else>
        Нет аккаунта? <RouterLink :to="{ name: 'register', query: route.query }">Зарегистрироваться</RouterLink>
      </p>
    </template>

    <template v-else>
      <RouterLink v-if="mode !== 'list'" :to="mode === 'edit' ? detailPath : listPath">
        ← {{ mode === 'edit' ? 'К записи' : section.title }}
      </RouterLink>
      <h1 v-if="mode === 'create'">{{ section.add }}</h1>
      <h1 v-else-if="mode === 'edit'">Редактирование</h1>
      <h1 v-else-if="record">{{ resource === 'orders' ? 'Заказ №' + record.id : record.name }}</h1>
      <h1 v-else>{{ section.title }}</h1>

      <p v-if="loading" role="status">Загрузка…</p>
      <button v-else-if="!ready" type="button" @click="load">Повторить</button>

      <template v-else-if="mode === 'list'">
        <RouterLink v-if="auth.staff || resource === 'orders'" :to="listPath + '/new'">+ {{ section.add }}</RouterLink>
        <p>Всего записей: {{ result.count }}</p>
        <p v-if="!result.results.length">{{ resource === 'orders' ? 'Пока нет заказов.' : 'Пока нет записей.' }}</p>
        <div v-else class="table-wrap">
          <table>
            <thead>
              <tr><th v-for="key in section.columns" :key="key" scope="col">{{ label(key) }}</th></tr>
            </thead>
            <tbody>
              <tr v-for="row in result.results" :key="row.id">
                <td v-for="(key, index) in section.columns" :key="key">
                  <RouterLink v-if="index === 0" :to="listPath + '/' + row.id">{{ show(row, key) }}</RouterLink>
                  <template v-else>{{ show(row, key) }}</template>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <nav v-if="result.previous || result.next" aria-label="Страницы списка">
          <RouterLink v-if="result.previous" :to="listPath + '?page=' + (page - 1)">← Назад</RouterLink>
          <span>Страница {{ page }}</span>
          <RouterLink v-if="result.next" :to="listPath + '?page=' + (page + 1)">Далее →</RouterLink>
        </nav>
      </template>

      <template v-else-if="mode === 'detail'">
        <dl>
          <div v-for="key in detailFields" :key="key">
            <dt>{{ label(key) }}</dt><dd>{{ show(record, key) }}</dd>
          </div>
        </dl>
        <RouterLink v-if="resource === 'pets' && record.available" :to="'/orders/new?pet=' + id">Оформить заказ</RouterLink>
        <template v-if="auth.staff || resource === 'orders'">
          <RouterLink :to="detailPath + '/edit'">Редактировать</RouterLink>
          <button type="button" :disabled="busy" @click="remove">Удалить</button>
        </template>
      </template>

      <form v-else @submit.prevent="save">
        <fieldset :disabled="busy">
          <label v-for="field in section.fields" :key="field.key">
            {{ field.label }}
            <select v-if="field.related || field.choices" v-model="values[field.key]"
              :required="field.required" :disabled="mode === 'edit' && field.fixed">
              <option v-if="field.related" value="">{{ options[field.key].length ? 'Выберите из списка' : 'Нет доступных вариантов' }}</option>
              <option v-for="option in options[field.key]" :key="option.id" :value="option.id">{{ option.name }} (#{{ option.id }})</option>
              <option v-for="(label, code) in field.choices" :key="code" :value="code">{{ label }}</option>
            </select>
            <textarea v-else-if="field.type === 'textarea'" v-model="values[field.key]" :maxlength="field.max" rows="3"></textarea>
            <input v-else v-model="values[field.key]" :type="field.type === 'price' ? 'text' : field.type || 'text'"
              :required="field.required" :maxlength="field.max" :max="field.type === 'date' ? today : undefined"
              :inputmode="field.type === 'price' ? 'decimal' : undefined"
              :pattern="field.type === 'price' ? '[0-9]{1,8}([.,][0-9]{1,2})?' : undefined">
          </label>
          <button>{{ busy ? 'Сохранение…' : 'Сохранить' }}</button>
        </fieldset>
      </form>
    </template>
  </main>
</template>

<style>
:root { font: 16px/1.5 system-ui, sans-serif; color: #23322a; background: #f5f7f4; }
* { box-sizing: border-box; }
body { margin: 0; }
header, main { max-width: 900px; margin: auto; padding: 1rem; }
header, nav { display: flex; flex-wrap: wrap; align-items: center; gap: .75rem; }
header { border-bottom: 1px solid #cdd8ce; }
a { color: #205536; margin-right: .4rem; }
.router-link-active, dt { font-weight: bold; }
form { max-width: 34rem; }
label { display: block; margin-bottom: .75rem; }
input, textarea, select, button { font: inherit; }
input, textarea, select { display: block; width: 100%; margin-top: .25rem; padding: .4rem; }
fieldset { min-width: 0; margin: 0; padding: 0; border: 0; }
button { padding: .35rem .7rem; cursor: pointer; }
.table-wrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; background: white; }
th, td { padding: .5rem; border: 1px solid #cdd8ce; text-align: left; }
th { background: #e8efe7; }
h1, dd { overflow-wrap: anywhere; }
dd { margin: 0 0 .75rem; white-space: pre-wrap; }
.notice, .error { padding: .6rem; white-space: pre-wrap; overflow-wrap: anywhere; }
.notice { color: #184528; background: #e3f0e2; }
.error { color: #8e2533; background: #faebec; }
</style>
