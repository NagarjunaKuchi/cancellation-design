<#import "template.ftl" as layout>
<@layout.registrationLayout displayMessage=true; section>
  <#if section = "form">
    <form id="kc-form-login" action="${url.loginAction}" method="post" autocomplete="on" novalidate>
      <label class="sr" for="username">Email</label>
      <input id="username" name="username" type="text" placeholder="Email" value="${(login.username!'')}" autofocus autocomplete="username" required>
      <label class="sr" for="password">Password</label>
      <input id="password" name="password" type="password" placeholder="Password" autocomplete="current-password" required>
      <button type="submit" id="kc-login" name="login">
        <svg width="14" height="14" viewBox="0 0 16 16" aria-hidden="true"><path d="M6 2h7a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H6" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M2 8h8M7.5 5l3 3-3 3" fill="none" stroke="currentColor" stroke-width="1.5"/></svg>
        Login
      </button>
      <p class="help" title="Contact Admin to manage password">Forgot password? Contact Admin.</p>
    </form>
  </#if>
</@layout.registrationLayout>
