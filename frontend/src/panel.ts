import {
  createApp,
  shallowRef,
  type App as VueApp,
} from 'vue'

import App from './App.vue'
import panelStyles from './style.css?inline'

import type {
  HomeAssistantConnection,
} from './services/areaGuardApi'

const DARK_BACKGROUND = '#10141c'

class AreaGuardPanel extends HTMLElement {
  private readonly _hass =
    shallowRef<HomeAssistantConnection | null>(null)

  private readonly _narrow = shallowRef(false)

  private _app: VueApp | null = null

  constructor() {
    super()

    this.attachShadow({
      mode: 'open',
    })
  }

  connectedCallback(): void {
    this._mount()
  }

  disconnectedCallback(): void {
    this._app?.unmount()
    this._app = null
  }

  set hass(value: HomeAssistantConnection | null) {
    this._hass.value = value
  }

  get hass(): HomeAssistantConnection | null {
    return this._hass.value
  }

  set narrow(value: boolean) {
    this._narrow.value = value
  }

  get narrow(): boolean {
    return this._narrow.value
  }

  private _mount(): void {
    if (this._app || !this.shadowRoot) {
      return
    }

    document.documentElement.style.margin = '0'
    document.documentElement.style.minHeight = '100%'
    document.documentElement.style.backgroundColor = DARK_BACKGROUND
    document.documentElement.style.colorScheme = 'dark'

    document.body.style.margin = '0'
    document.body.style.minHeight = '100vh'
    document.body.style.backgroundColor = DARK_BACKGROUND
    document.body.style.colorScheme = 'dark'

    const styleElement = document.createElement('style')
    styleElement.textContent = panelStyles

    const mountPoint = document.createElement('div')
    mountPoint.id = 'area-guard-root'

    this.shadowRoot.replaceChildren(
      styleElement,
      mountPoint,
    )

    const app = createApp(App)

    app.provide('areaGuardHass', this._hass)
    app.provide('areaGuardNarrow', this._narrow)

    this._app = app

    app.mount(mountPoint)
  }
}

if (!customElements.get('area-guard-panel')) {
  customElements.define(
    'area-guard-panel',
    AreaGuardPanel,
  )
}