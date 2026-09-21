import { apiRequest } from './client'
import type { RegisterRequest, TokenOut, UserOut } from './types'

/** POST /auth/login：OAuth2 表单格式，不是 JSON。 */
export function login(
  username: string,
  password: string,
): Promise<TokenOut> {
  return apiRequest<TokenOut>('/auth/login', {
    method: 'POST',
    form: { username, password },
    skipAuth: true,
  })
}

/** POST /auth/register：成功后只返回用户信息，需要再登录拿 token。 */
export function register(payload: RegisterRequest): Promise<UserOut> {
  return apiRequest<UserOut>('/auth/register', {
    method: 'POST',
    body: payload,
    skipAuth: true,
  })
}
