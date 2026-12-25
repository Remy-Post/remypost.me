import { createContext, useContext } from 'react';

/**
 * The site in two languages. English is at /…, Canadian French at /fr/…, each printed as pages of its own; a visitor
 * downloads the words of one language only, and changing it is an ordinary link to the same page in the other.
 */
const LOAD = {
  en: () => import('./content/en/index.js'),
  fr: () => import('./content/fr/index.js'),
};
export const languages = Object.keys(LOAD);
export const loadCopy = async (lang) => (await LOAD[lang]()).default;

/** Where a language's pages start: the router's basename. */
export const baseOf = (lang) => (lang === 'en' ? '/' : `/${lang}`);
export const langOf = (pathname) => (/^\/fr(\/|$)/.test(pathname) ? 'fr' : 'en');
/** The full address of a page in a language. */
export const addressIn = (lang, path) => (lang === 'en' ? path : `/${lang}${path === '/' ? '' : path}`);

const Copy = createContext(null);
export const CopyProvider = Copy;
export const useCopy = () => useContext(Copy);
